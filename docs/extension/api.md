# LabelForge processing API v1

Available in server 0.7.0. Saving to history needs 0.7.2. The API starts disabled. In **Settings → Security**, enable the Companion API and generate a separate key for each device. Copy the key before closing the panel. Supply it in the `X-API-Key` header on every API request. Keep keys out of URLs, screenshots, source control and logs.

## Access and storage

The same host, client network and trusted proxy checks apply to the API and the web app. A valid processing key replaces the web sign-in cookie only on the routes below. External sign-in proxies must still authorize the request. A proxy that redirects API requests to a login page is incompatible with the companion's cookie-free requests.

Anyone who can use the web interface can manage keys. On a shared network restrict allowed devices or configure HTTPS with authentication before enabling the API. Plain HTTP exposes keys and labels to observers. The extension allows HTTP only on localhost, 127.0.0.1 or private IPv4 addresses. HTTPS requires a certificate trusted by Chrome. No public domain is needed for standalone printing or local HTTP.

The server stores a digest of each random key, a device name, creation time and last authenticated request time in settings.db. It supports up to 32 devices. **Revoke** removes one device. **Disable API** removes all keys. Revocation blocks subsequent requests. A database restore can bring back earlier keys, so revoke and reissue them after restoring an old backup.

API processing can use existing layout profiles. It never writes learning corrections. Only `POST /api/v1/history` saves a label, and only while history is on. Device keys cannot change settings, or list, read or delete history. As with other HTTP services, configure intermediaries to avoid logging headers and bodies.

## Requests

| Method and path | Request | Result |
| --- | --- | --- |
| `GET /api/v1/status` | Key only | JSON with `app`, `api`, `version` and `history`, the number of days labels are kept or 0 when off |
| `POST /api/v1/parse` | Raw PDF, JPEG or PNG | JSON with a `labels` array, empty if none detected |
| `POST /api/v1/render` | Raw document and optional `X-Options` | One image-only 4 × 6″ PDF of the selected region |
| `POST /api/v1/history` | JSON with `w`, `h`, `png` and `stream` | JSON with `saved` and `days` |

Use `application/pdf`, `image/jpeg` or `image/png` as Content-Type. Send raw bytes, up to 20 MiB, 50 PDF pages or 16 megapixels for a single image. Do not use multipart encoding. Responses use `Cache-Control: no-store`.

Parse returns the zero-based page, normalized crop box, clockwise angle, pixel dimensions (`w`, `h`), review flag (`ready`) and base64 PNG (`png`) for each label. Check the preview before printing. When `ready` is false, verify the crop and rotation manually.

Render uses the first page in full with no rotation by default. To reproduce a detected crop, pass its page, box and angle as JSON in the `X-Options` header. Box coordinates are left, top, right and bottom fractions of the page, relative to the top left. Images are first centered on a landscape or portrait label page. Allowed angles are 0, 90, 180 and 270 degrees.

```json
{"page": 0, "box": [0.1, 0.2, 0.9, 0.6], "angle": 90}
```

For history, `png` is a base64 PNG and `stream` is the same image as base64 zlib-compressed 8-bit RGB rows. Both must match `w` and `h`, up to 6 megapixels. Send `application/json`. A 409 response means history is off and 507 means it is full.

Check the key and API toggle on 401, the access policy on 403, the size on 413 and the media type on 415. A 422 response indicates that the worker could not process the document. Retry a busy server (503) later.

[Companion setup](README.md) · [Server access](../access.md)
