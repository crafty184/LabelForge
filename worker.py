"""Short-lived PDF worker. Only JSON metadata and image streams cross the pipe."""

import base64
import hashlib
import io
import json
import resource
import sys
import zlib
from collections import Counter

if sys.platform == "linux":
    resource.setrlimit(resource.RLIMIT_AS, (510 << 20, 510 << 20))
resource.setrlimit(resource.RLIMIT_CPU, (50, 55))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

import pymupdf as pdf
import zxingcpp
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 25_000_000
pdf.TOOLS.mupdf_display_errors(False)
pdf.TOOLS.mupdf_display_warnings(False)


def encode(data):
    return base64.b64encode(data).decode()


def preview(im, size):
    small = im.copy()
    small.thumbnail((size, size))
    buf = io.BytesIO()
    small.save(buf, "PNG")
    return encode(buf.getvalue())


def render(page, box, scale):
    scale = min(scale, 2400 / max(box.width, box.height))
    pix = page.get_pixmap(
        matrix=pdf.Matrix(scale, scale), clip=box, colorspace=pdf.csRGB, annots=False
    )
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def borders(page):
    drawings = page.get_drawings()
    # Some exporters stroke the entire dashed cut line in one rectangle.
    for d in drawings:
        dash = (d.get("dashes") or "").partition("[")[2].partition("]")[0]
        if dash.strip() and len(d["items"]) == 1 and d["items"][0][0] == "re":
            r = d["rect"] * page.rotation_matrix
            if min(r.width, r.height) > 130 and page.rect.contains(r):
                yield pdf.Rect(r.x0 + 2, r.y0 + 2, r.x1 - 2, r.y1 - 2)
    # Some PDF generators group all the individual dashes on a side in one path.
    sides = [
        d["rect"] * page.rotation_matrix
        for d in drawings
        if len(d["items"]) >= 20
        or (d.get("dashes") or "").startswith("[ ")
        and d.get("dashes") != "[] 0"
    ]
    horizontal = [r for r in sides if r.width > 130 and r.height < 4][:40]
    vertical = [r for r in sides if r.height > 130 and r.width < 4][:40]
    for t in horizontal:
        for b in horizontal:
            if b.y0 - t.y1 < 130 or abs(t.x0 - b.x0) + abs(t.x1 - b.x1) > 6:
                continue
            edges = [v for v in vertical if abs(v.y0 - t.y0) + abs(v.y1 - b.y1) < 8]
            if all(any(abs(v.x0 - x) < 4 for v in edges) for x in (t.x0, t.x1)):
                yield pdf.Rect(t.x0 + 2, t.y1, t.x1 - 2, b.y0) & page.rect


def surrounds(d, r):
    """An unfilled rectangle drawn around an image leaves its pixels untouched."""
    if d["type"] != "s" or len(d["items"]) != 1 or d["items"][0][0] != "re":
        return False
    edge = (d.get("width") or 0) / 2
    x0, y0, x1, y1 = d["rect"]
    return pdf.Rect(x0 + edge, y0 + edge, x1 - edge, y1 - edge).contains(r)


def normalized(r, page):
    return [round(x / n, 6) for x, n in zip(r, [page.rect.width, page.rect.height] * 2)]


def shape(r):
    return 0.52 < min(r.width, r.height) / max(r.width, r.height) < 0.84


def output(im, angle):
    im = im.rotate(-angle, expand=True).convert("RGB")
    if im.width * im.height > 6_000_000:
        im.thumbnail((2000, 3000))
    # Use the same lossless pixels for the PDF and native print view.
    buf = io.BytesIO()
    im.save(buf, "PNG")
    compressed = zlib.compress(im.tobytes(), 3)
    return dict(
        png=encode(buf.getvalue()),
        stream=encode(compressed),
        w=im.width,
        h=im.height,
        key=hashlib.sha256(compressed).hexdigest(),
    )


def analyze(page, manual, profiles):
    if not (10 < page.rect.width < 5000 and 10 < page.rect.height < 5000):
        raise ValueError()
    if manual:
        coords = manual["box"]
        if len(coords) != 4 or not all(0 <= v <= 1 for v in coords):
            raise ValueError()
        rect = pdf.Rect(
            *(v * n for v, n in zip(coords, [page.rect.width, page.rect.height] * 2))
        )
        if (
            rect.width < 2
            or rect.height < 2
            or manual["angle"] not in (0, 90, 180, 270)
        ):
            raise ValueError()
        return output(
            render(page, rect, 1800 / max(rect.width, rect.height)), manual["angle"]
        )

    text = " ".join(page.get_text().lower().split())
    amazon = "return mailing label" in text
    frames = list(borders(page))
    images = page.get_image_info(xrefs=True)
    if len(images) > 400:
        raise ValueError()
    native = abs(page.rect.width - 288) < 0.5 and abs(page.rect.height - 432) < 0.5
    if native:
        # Keep the page as a unit, including its existing printer margins.
        images = []
    candidates = []
    for item in images:
        r = pdf.Rect(item["bbox"]) * page.rotation_matrix
        if min(r.width, r.height) < 95 or not shape(r) or not page.rect.contains(r):
            continue
        if any(r.contains(f) and r.get_area() > f.get_area() * 1.2 for f in frames):
            continue
        border = any(max(abs(a - b) for a, b in zip(r, f)) < 10 for f in frames)
        direct = (
            item["xref"]
            and not page.rotation
            and not item.get("has-mask")
            and item["width"] * item["height"] <= 6000000
            and item["transform"][0] > 0
            and item["transform"][3] > 0
            and not any(page.get_text("words", clip=r))
            and not any(
                d["rect"].intersects(r) and not surrounds(d, r)
                for d in page.get_drawings()
            )
            and sum(pdf.Rect(i["bbox"]).intersects(r) for i in images) == 1
        )
        candidates.append((r, item["xref"] if direct else None, border))
    for r in frames:
        if shape(r) and not any(r.intersects(x[0]) for x in candidates):
            candidates.append((r, None, True))
    whole_page = not candidates
    if whole_page:
        candidates.append((page.rect, None, False))
    if len(candidates) > 12:
        raise ValueError()
    result = dict(source=preview(render(page, page.rect, 1.6), 1100), labels=[])
    # A standalone insert can carry several perfectly readable codes. Keep the
    # source available for manual selection, including inserts on page one.
    if (
        "return authorization slip" in text
        and "label" not in text
        and not native
        and not frames
    ):
        result["skipped"] = "Return authorization slip"
        return result
    for index, (r, xref, border) in enumerate(candidates):
        if xref:
            im = Image.open(
                io.BytesIO(page.parent.extract_image(xref)["image"])
            ).convert("RGB")
        else:
            im = render(page, r, 1800 / max(r.width, r.height))
        codes = [
            c
            for c in zxingcpp.read_barcodes(im)
            if c.valid
            and str(c.format) in ("Code 128", "Code 39", "ITF", "PDF417", "MaxiCode")
        ]
        box = normalized(r, page)
        signature = [
            round(page.rect.width),
            round(page.rect.height),
            amazon,
            border,
            index,
            len(candidates),
            *[round(n * 50) for n in box],
        ]
        sig = hashlib.sha256(json.dumps(signature).encode()).hexdigest()[:24]
        if not index:
            result["sig"] = sig
        profile = profiles.get(sig)
        if not codes and not profile and not (border and amazon):
            continue
        if len(codes) < 2 and not (
            amazon
            or border
            or abs(r.width / r.height - 2 / 3) < 0.02
            or xref
            or profile
        ):
            continue
        votes = Counter((-c.rotation) % 360 for c in codes)
        # Counter.most_common(1) imports heapq lazily, after seccomp blocks open.
        angle = max(votes, key=votes.get, default=90 if r.width > r.height else 0)
        upright = (r.width > r.height) == (angle in (90, 270))
        ready = (
            len(codes) >= 2
            and len(votes) == 1
            and not (whole_page and not native and amazon)
            and upright
            and shape(r)
            and (
                border
                or amazon
                or abs(r.width / r.height - 2 / 3) < 0.02
                or (xref and abs(r.width / r.height - 1.5) < 0.05)
            )
        )
        original = dict(box=box, angle=angle)
        reason = "Cut lines + barcodes" if border else "Barcode orientation"
        if not ready:
            reason = "Check crop and orientation"
        if profile:
            box, angle = profile["box"], profile["angle"]
            safe = all(
                a <= b + 0.002 for a, b in zip(box[:2], original["box"][:2])
            ) and all(a >= b - 0.002 for a, b in zip(box[2:], original["box"][2:]))
            ready = (
                ready and safe and angle == original["angle"] and profile["count"] >= 2
            )
            reason = "Learned layout" if ready else "Review learned crop"
            if box != original["box"]:
                imrect = pdf.Rect(
                    *(
                        v * n
                        for v, n in zip(box, [page.rect.width, page.rect.height] * 2)
                    )
                )
                im = render(page, imrect, 1800 / max(imrect.width, imrect.height))
        # Compare a keyed token for the full barcode set only within this run.
        identity = (
            hashlib.sha256(b"|".join(sorted(c.bytes for c in codes))).hexdigest()
            if len(codes) > 1
            else None
        )
        bounds = im.convert("L").point(lambda p: 255 if p < 215 else 0).getbbox()
        keep = bool(
            native
            and bounds
            and box == [0, 0, 1, 1]
            and angle in (0, 180)
            and bounds[0] >= im.width * 0.03
            and bounds[1] >= im.height * 0.02
            and bounds[2] <= im.width * 0.97
            and bounds[3] <= im.height * 0.98
        )
        result["labels"].append(
            dict(
                identity=identity,
                keep=keep,
                sig=sig,
                box=box,
                angle=angle,
                original=original,
                ready=bool(ready),
                reason=reason,
                **output(im, angle),
            )
        )
    return result


def image_document(data, media):
    # Keep all image decoding in the same restricted worker as PDF parsing.
    with Image.open(
        io.BytesIO(data), formats=["PNG" if media == "image/png" else "JPEG"]
    ) as img:
        w, h = img.size
        if w * h > 16_000_000 or min(w, h) < 40 or getattr(img, "n_frames", 1) != 1:
            raise ValueError()
        try:
            # Match browsers, which honor the camera rotation tag.
            img = ImageOps.exif_transpose(img)
        except MemoryError:
            raise
        except Exception:
            pass  # Ignore damaged metadata. The pixels are still usable.
        w, h = img.size
        rgba = img.convert("RGBA")
        rgb = Image.new("RGB", (w, h), "white")
        rgb.paste(rgba, mask=rgba.getchannel("A"))
        return one_page(rgb, landscape=w > h)


def one_page(img, landscape=False):
    buf = io.BytesIO()
    img.save(buf, "PNG")
    with pdf.open() as doc:
        page = doc.new_page(
            width=432 if landscape else 288, height=288 if landscape else 432
        )
        page.insert_image(page.rect, stream=buf.getvalue(), keep_proportion=True)
        return doc.tobytes()


def run(data, opts):
    if opts.get("media") in ("image/png", "image/jpeg"):
        data = image_document(data, opts["media"])

    if b"%PDF-" not in data[:1024]:
        return {"error": "Select a valid PDF."}
    with pdf.open(stream=data, filetype="pdf") as doc:
        if doc.needs_pass:
            return {"error": "Password-protected PDF. Unlock it first."}
        if not 0 < len(doc) <= opts["limit"]:
            return {"error": "Batch limit is 50 pages."}
        action = doc.xref_get_key(doc.pdf_catalog(), "OpenAction")
        if (
            doc.embfile_count()
            or doc.is_form_pdf
            or action[0] not in ("array", "null")
            or any(
                doc.xref_get_key(doc.pdf_catalog(), k)[0] != "null"
                for k in ("AA", "Names/JavaScript")
            )
        ):
            return {
                "error": "Active content or forms unsupported. Use a flattened PDF."
            }
        if "box" in opts:
            result = analyze(doc[opts["page"]], opts, {})
            if opts.get("media"):
                with Image.open(io.BytesIO(base64.b64decode(result["png"]))) as img:
                    # Saving an opened image looks up the working folder, which
                    # the sandbox refuses. A copy does not.
                    return {"pdf": encode(one_page(img.copy()))}
            return result
        pages = []
        size = 0
        for page in doc:
            p = analyze(page, None, opts.get("profiles", {}))
            size += len(json.dumps(p))
            if size > 32 << 20:
                return {"error": "Large rendered batch. Split this PDF."}
            pages.append(p)
        return dict(pages=pages)


def warm_up():
    # Initialize image codecs and render a text page before locking down I/O.
    Image.init()
    with pdf.open() as doc:
        page = doc.new_page()
        page.insert_text((20, 20), "Test")
        run(doc.tobytes(), {"limit": 1})
    # Cropping and rendering load more on first use, for each accepted format.
    for media in ("image/png", "image/jpeg"):
        run_sample(media)


def run_sample(media):
    sample = io.BytesIO()
    Image.new("RGB", (80, 120), "white").save(sample, media[6:].upper())
    crop = {"limit": 1, "page": 0, "box": [0, 0, 1, 1], "angle": 90, "media": media}
    return run(sample.getvalue(), crop)


def restrict_linux():
    import ctypes as c
    import errno

    warm_up()
    lib = c.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = c.c_void_p
    ctx = c.c_void_p(lib.seccomp_init(0x7FFF0000))
    if not ctx:
        raise RuntimeError("Cannot initialize seccomp")
    denied = """socket socketpair connect open openat openat2 creat execve execveat
        fork vfork clone clone3 ptrace process_vm_readv process_vm_writev
        pidfd_getfd io_uring_setup open_by_handle_at kill tkill tgkill unlink
        unlinkat rename renameat renameat2 link linkat symlink symlinkat truncate
        getcwd chmod fchmod fchmodat mkdir mkdirat rmdir mount bpf mknod mknodat chown
        fchown lchown fchownat utime utimes utimensat futimesat setxattr
        lsetxattr fsetxattr removexattr lremovexattr fremovexattr memfd_create
        userfaultfd unshare setns chroot pivot_root umount2 move_mount fsopen
        fsmount open_tree mount_setattr add_key request_key keyctl
        perf_event_open rt_sigqueueinfo rt_tgsigqueueinfo pidfd_open
        pidfd_send_signal io_setup shmget msgget semget setrlimit
        name_to_handle_at inotify_init inotify_init1 fanotify_init""".split()
    for name in denied:
        number = lib.seccomp_syscall_resolve_name(name.encode())
        if number >= 0 and lib.seccomp_rule_add(ctx, 0x50000 | errno.EPERM, number, 0):
            raise RuntimeError("Cannot set worker restriction")
    if lib.seccomp_load(ctx):
        raise RuntimeError("Cannot restrict worker")
    lib.seccomp_release(ctx)


def restrict_mac():
    """Deny files, network, programs and services, which Linux does with seccomp."""
    import ctypes as c

    warm_up()
    lib = c.CDLL("/usr/lib/libSystem.B.dylib")
    lib.sandbox_init.argtypes = [c.c_char_p, c.c_uint64, c.POINTER(c.c_char_p)]
    error = c.c_char_p()
    if lib.sandbox_init(b"(version 1)(deny default)", 0, c.byref(error)):
        raise RuntimeError("Cannot restrict worker")


def restrict():
    if sys.platform == "linux":
        restrict_linux()
    elif sys.platform == "darwin":
        restrict_mac()


def self_test():
    """Exercise the barcode-dependent rotation path inside the worker sandbox."""
    label = Image.new("L", (800, 1200), 255)
    for y, value in [(200, "ROUTE123"), (750, "SYNTHETIC001")]:
        code = zxingcpp.create_barcode(value, zxingcpp.BarcodeFormat.Code128)
        pixels = zxingcpp.write_barcode_to_image(code, scale=3)
        height, width = memoryview(pixels).shape
        label.paste(Image.frombytes("L", (width, height), bytes(pixels)), (50, y))
    image = io.BytesIO()
    label.transpose(Image.Transpose.ROTATE_90).save(image, "PNG")
    with pdf.open() as doc:
        page = doc.new_page(width=612, height=792)
        page.insert_text((30, 45), "Return Mailing Label")
        page.insert_image(pdf.Rect(36, 115, 576, 475), stream=image.getvalue())
        doc.new_page(width=612, height=792)
        result = run(doc.tobytes(), {"limit": 2})
    first, second = result["pages"]
    if len(first["labels"]) != 1 or second["labels"]:
        raise RuntimeError("Worker failed label detection")
    found = first["labels"][0]
    if not found["ready"] or (found["angle"], found["w"], found["h"]) != (
        90,
        800,
        1200,
    ):
        raise RuntimeError("Worker failed label orientation")
    for media in ("image/png", "image/jpeg"):
        if not base64.b64decode(run_sample(media)["pdf"]).startswith(b"%PDF-"):
            raise RuntimeError("Worker failed to render a crop")
    print("LabelForge self-test passed: barcode detection, rotation and output.")


if __name__ == "__main__":
    restrict()
    if "--check" in sys.argv:
        if sys.platform != "linux":
            # Report a file opened after warm-up, which the sandbox would refuse.
            def deny_open(event, args):
                if event == "open":
                    raise PermissionError("File opened after worker warm-up")

            sys.addaudithook(deny_open)
        self_test()
        sys.exit()
    try:
        opts = json.loads(sys.stdin.buffer.readline())
        print(json.dumps(run(sys.stdin.buffer.read(), opts)))
    except PermissionError:
        print(
            json.dumps(
                {
                    "error": "Worker blocked a required operation. Run the installed worker self-test."
                }
            )
        )
    except MemoryError:
        print(
            json.dumps({"error": "Document exceeds worker memory. Try a smaller PDF."})
        )
    except Exception:
        print(json.dumps({"error": "Unable to read this PDF or selection."}))
