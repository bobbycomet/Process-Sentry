# Changelog

## [3.3.0] - 2026-12-03

### Added

- Build a systemd-only Debian package and a separate OpenRC installation archive in GitHub Actions.
- Add per-process cgroup v2 CPU quotas, with CPU and I/O weights in an owned delegated subtree.
- Use process CPU affinity when determining available CPUs, including cpusets and containers.
- Wire the documented prediction, logging, and advanced configuration settings into the daemon.

### Fixed

- Prevent habit scores from rising on every poll while a process remains throttled; scores now rise once per throttling episode.
- Protect saved priorities from PID reuse by tracking process start times.
- Fall back to `nice`/`ionice` when cgroup v2 controllers are unavailable or not delegated.
- Honor configured metric history size and pattern-match threshold.

### Changed

- Bump the Debian package version to 3.3.0.
- Make the OpenRC tarball a complete installation bundle with the daemon, configuration, and init script.

## [3.2.1] - 2026-11-22

### Fixed

- Keep the Debian package systemd-only by removing the OpenRC `/etc/init.d` and runit service scripts, preventing Debian/Ubuntu from passing an OpenRC script to `update-rc.d`.
- Publish the OpenRC service script as a separate download for OpenRC users.

### Changed

- Bump the Debian package version to 3.2.1.

## [3.2.0] - 2026-11-20

### Added

- Track learned process habits by executable name and a hash of the command line, reducing collisions between distinct invocations.
- Support `thresholds.cpu_count_mode` values `physical` and `logical` for CPU percentage normalization.
- Write cgroup setup and fallback information to `/var/lib/process-sentry/status.json`.
- Include the systemd service definition.

### Changed

- Replace the daemon and service definitions with the supplied v3 updates.
- Bump the Debian package version to 3.2.0.

## [3.1.1] - 2026-07-05

- Adjust habit decay defaults and correct GameMode daemon exclusions.

## [3.1.0] - 2026-04-11

- Add gaming and Appify handling, cgroup memory limits, and performance and reliability fixes.
