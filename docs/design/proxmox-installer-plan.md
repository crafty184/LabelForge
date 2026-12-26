# LabelForge Proxmox installer plan

> Historical design notes. For current behavior, see the [user guide](../usage.md) and [installation guide](../installer-pilot.md).


**Implemented in the [0.4.0 pilot](../installer-pilot.md).** The original plan below records the intended rollout. The [current installation guide](../installer-pilot.md) supersedes this plan. From 0.4.2, prefer upstream Core defaults and document the reason for each exception. Nesting and keyctl now follow Core.

## What the user should experience

1. Run the familiar LabelForge one-liner as root in the Proxmox node shell. See a LabelForge banner and a keyboard-driven dialog with Default Install highlighted. Arrow keys select, Enter accepts and Escape goes back or exits safely.
2. Choose Default Install. Use the next available ID, hostname labelforge, Debian 13 amd64, unprivileged, 1 CPU, 1024 MiB RAM, 4 GiB disk, DHCP and boot on start. Show a storage picker only when there is a real choice. Explain which subnet can reach the passwordless app.
3. Alternatively, choose Advanced Install. Navigate the numbered steps with Next and Back, correct invalid entries without starting over, review settings and optionally save defaults. Show App Defaults only after settings have been saved. Preserve the User Defaults and Settings entries for repeat installations.
4. Watch short progress messages as the host prepares storage, creates the guest, waits for networking, installs packages, starts the service and checks label processing. Keep package output in a local log unless verbose mode is chosen. Show retries as pending. A transient connection refusal during startup should not look like a failed install.
5. On success, show the container ID, web address, allowed subnet and update command. Put the same access information in the Proxmox container notes. On failure, show the stage, useful error, log location and explicit recovery choices.

## Differences to close

| Today | Target and evidence |
| --- | --- |
| A numbered Bash prompt followed by free-text fields. Most validation errors exit. | Use Core's terminal dialogs, navigation, field validation and final review. The current upstream wizard documents 32 steps. [Wizard](https://community-scripts.org/docs/misc/wizard) |
| Default mode silently picks a preferred or first active storage. | Resolve template and root storage separately. Auto-select one eligible pool, prompt among several and validate saved choices. [Defaults and storage](https://community-scripts.org/docs/guides/defaults_system_guide) |
| Four messages interleaved with package and service output. | Use the engine's progress, logging and recovery helpers. Keep detailed logs available locally. [Guest installation](https://community-scripts.org/docs/install/readme) and [host lifecycle](https://community-scripts.org/docs/misc/containers) |
| The one-liner always creates a guest. Updates require a source checkout. | Provide an in-guest update command that checks an installed version and preserves configuration. [Container updates](https://community-scripts.org/docs/misc/updates) |

## Implementation order

### 1. Prove integration in a disposable guest

Create a pilot branch with a host entry point at `ct/labelforge.sh` and a guest adapter at `install/labelforge-install.sh`. Use the [documented host and update structure](https://community-scripts.org/docs/ct/readme). Keep the application managed in LabelForge's repository. No upstream listing or endorsement is assumed.

Pin the two [source roots](https://community-scripts.org/docs/guides/source_origin) separately. Set `COMMUNITY_SCRIPTS_URL` to the tested LabelForge revision and `COMMUNITY_SCRIPTS_CORE_URL` to a reviewed Core revision before loading the engine. Verify that the guest installer and updater both resolve to LabelForge. Check downloaded scripts against a reviewed manifest before privileged execution. Keep the existing installer pin intact while the pilot runs.

**Go/no-go check** — Verify the selected engine revision supports the required constraints below. If direct use would require changing shared host settings or loading unverified scripts, keep the current provisioning code and adapt the relevant pinned terminal UI components locally, retaining required license notices. Do not ship a second set of text prompts layered on top of Core.

### 2. Apply LabelForge defaults and limits

- Use Core's host checks, storage discovery and wizard. Validate the resolved plan before creating anything. Reject incompatible OS substitutions, privileged guests, unsupported architectures or resources below LabelForge's minimum. Keep nesting, passthrough, privileged features and root SSH off by default.
- Support DHCP and static IPv4 with gateway, bridge, DNS and VLAN selection. Derive access from the guest's trusted private subnet or a validated narrower network that includes its address. Show the effective network and the absence of authentication. Do not expose a public listener.
- Keep saved choices separate from unrelated host installations. Do not change another app's diagnostics preferences, inject credentials or run inherited host hooks. Disable telemetry and test outbound destinations. Core documents its own [diagnostics setting](https://community-scripts.org/docs/misc/telemetry), so verify isolation before adopting it.
- Keep the existing native Debian path for users who already have a container. Reuse one application installation function so dependencies, service permissions, data locations and health checks stay identical.

### 3. Make success meaningful

Run the worker's barcode self-test as the service account after Linux restrictions are active. Then submit an in-memory synthetic, sideways label plus an insert through the running HTTP service. Require one upright 4 × 6 result and zero insert labels. Use a generated fixture with no names or addresses. A successful homepage response alone must never mark the deployment healthy.

Distinguish worker failure, DNS failure, storage exhaustion, unavailable templates and DHCP timeout. Offer local logs and a retry where safe. Preserve a failed guest by default. Require explicit confirmation before removing a guest created by this run. Never modify a pre-existing guest during installation.

### 4. Update and release

Add an in-guest updater with version comparison, checksum verification, settings backup, staged release, health tests and rollback. Never overwrite an unrelated update command. Document an opt-in migration for earlier installations without changing their ID, address, profiles or history. Updating must never run the creation wizard.

| Release test | Pass condition |
| --- | --- |
| Default and advanced | Compare both flows side by side with a current Community Scripts app in the Proxmox browser console and over SSH. Verify keyboard navigation, summary and cancellation. |
| Pool and network cases | Test one and multiple pools, missing bridge, invalid ID, DHCP and static addressing. A rejected configuration leaves no new CT. |
| Actual Debian 13 guest | Run real provisioning on a disposable host or isolated test guest. Verify reboot, LAN reachability and the sandboxed HTTP test. |
| Failure and recovery | Simulate no DHCP, unavailable package source and a worker regression. No premature success, leaked PDF data or deletion of existing guests. |
| Upgrade and rollback | Upgrade an older disposable installation with saved profiles. Force a failed health check and confirm rollback retains settings. |
| Privacy | Check host settings before and after. Verify no diagnostics traffic, no runtime internet requirement and no private fixtures in Git. |

Switch the stable one-liner only after all gates pass. Keep a documented, pinned fallback for the previous installer. Leave the user's running container untouched during this pilot.
