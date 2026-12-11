# Preparing a private installer release without GitHub Actions

This procedure produces the same files as the **Private release preparation** workflow
(`.github/workflows/release-preparation.yml`), using the same scripts, on the maintainer's own
machines. Use it while GitHub Actions is disabled. Its output is what `bugatlas update`,
`bugatlas update --from`, `bugatlas-install.sh` and `BugAtlas-Setup.exe` expect, and it
passes the same integrity checks.

Nothing in steps 1–4 publishes anything. Only step 5 does, and it needs explicit approval from
a maintainer for that version.

## What `bugatlas update` requires of a release

| Requirement | Where it is checked |
| --- | --- |
| Tag `v<version>` points to the exact source revision of the artifacts | `bugatlas update` compares the tag commit with `bugatlas-release.json` |
| The release is published, not a draft (it can be a pre-release) | Draft releases are ignored |
| `bugatlas-release.json` is attached and lists every file with its SHA-256 | Download is refused if the digest differs |
| The platform bundle is named `bugatlas-<version>-<platform>-x86_64.<tar.gz/zip>` | Each computer picks its own bundle |
| Every bundle was built from that revision and version | `write-release-manifest.py` refuses mismatches, and the update refuses them again |

`tests/integration/test_manual_release_channel.py` builds a release directory with
`write-release-manifest.py` and runs `bugatlas update` against it.

## 1. Choose the revision

On a Linux x86_64 machine, check out the commit on `main` that will become the release. It
must be pushed to GitHub, and the working tree must be clean.

```sh
git switch main && git pull --ff-only
git status --short            # must print nothing
VERSION=$(python3 -c 'import tomllib;print(tomllib.load(open("pyproject.toml","rb"))["project"]["version"])')
COMMIT=$(git rev-parse HEAD)
python3 scripts/validate-release-metadata.py "$VERSION"
uv sync --locked && uv run --locked pytest
```

## 2. Build and test the Linux installer (Linux x86_64)

```sh
rm -rf dist out
uv run --locked python scripts/build-private-distribution.py --revision HEAD --output dist
uv run --locked python scripts/build-installer-bundle.py --wheel dist/bugatlas-$VERSION-py3-none-any.whl --output out
uv run --locked python scripts/render-linux-installer.py --bundle out/bugatlas-$VERSION-linux-x86_64.tar.gz --output out/bugatlas-install.sh
git show 543ea7105dcb3edeae27570f1aa8a43e34c69fd1:scripts/install-bugatlas.py > /tmp/legacy-install-bugatlas.py
uv run --no-project --python 3.12 python scripts/validate-installer-lifecycle.py --bundle out/bugatlas-$VERSION-linux-x86_64.tar.gz --linux-installer out/bugatlas-install.sh --wheel dist/bugatlas-$VERSION-py3-none-any.whl --legacy-installer /tmp/legacy-install-bugatlas.py --report out/lifecycle-linux.json
```

Run the last command as a normal user, not root: as root, the permissions scenario does not
apply. It must report `0 failed`.

## 3. Build and test the Windows installer (Windows 10/11 x64)

You need Git, [uv](https://docs.astral.sh/uv/) and
[Inno Setup 6](https://jrsoftware.org/isdl.php) (`winget install JRSoftware.InnoSetup`).
No administrator rights are needed for the build. In PowerShell, check out **the same
commit** as in step 1:

```powershell
git fetch origin; git checkout <COMMIT from step 1>
Remove-Item -Recurse -Force dist, out -ErrorAction SilentlyContinue
uv run --locked python scripts/build-private-distribution.py --revision HEAD --output dist
$wheel = (Get-ChildItem dist\bugatlas-*-py3-none-any.whl).FullName
uv run --locked python scripts/build-installer-bundle.py --wheel $wheel --output out --keep-directory
$meta = Get-Content out\bugatlas-bundle\bundle.json | ConvertFrom-Json
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" "/DAppVersion=$($meta.version)" "/DSourceCommit=$($meta.source_commit)" "/DBundleDir=$PWD\out\bugatlas-bundle" "/DOutputDir=$PWD\out" packaging\windows\BugAtlas.iss
Remove-Item -Recurse -Force out\bugatlas-bundle
git show 543ea7105dcb3edeae27570f1aa8a43e34c69fd1:scripts/install-bugatlas.py | Out-File -Encoding utf8 $env:TEMP\legacy-install-bugatlas.py
$bundle = (Get-ChildItem out\bugatlas-*-windows-x86_64.zip).FullName
uv run --no-project --python 3.12 python scripts/validate-installer-lifecycle.py --bundle $bundle --setup-exe out\BugAtlas-Setup.exe --wheel $wheel --legacy-installer $env:TEMP\legacy-install-bugatlas.py --report out\lifecycle-windows.json
```

If Inno Setup was installed per user, `ISCC.exe` is under
`%LOCALAPPDATA%\Programs\Inno Setup 6`. Check that `$meta.source_commit` equals `COMMIT`. The
validation must report `0 failed`. Keep `out\lifecycle-windows.json`: it is the first
recorded Windows evidence for this phase.

Then check the installed result by hand, once, in Codex Desktop. Use the operator checks in
[the Phase 09.7.6 report](PHASE_09_7_6_INSTALLATION.md).

Copy `out\BugAtlas-Setup.exe` and `out\bugatlas-<version>-windows-x86_64.zip` to the Linux
machine, into the `out/` directory from step 2.

## 4. Assemble and verify the release directory (Linux)

```sh
rm -rf release && mkdir release
cp out/BugAtlas-Setup.exe out/bugatlas-install.sh out/bugatlas-$VERSION-linux-x86_64.tar.gz out/bugatlas-$VERSION-windows-x86_64.zip release/
cp dist/bugatlas-$VERSION-py3-none-any.whl dist/bugatlas-$VERSION.tar.gz release/
python3 scripts/write-release-manifest.py --directory release --version "$VERSION" --commit "$COMMIT" --repository DouglasScholl/BugAtlas
(cd release && sha256sum -c SHA256SUMS)
```

`write-release-manifest.py` stops if any file is missing, if an unexpected file is present,
or if a bundle was built from another version or revision. The `release/` directory is the
complete candidate. To hand it to a user without GitHub, share it through an approved
private channel. Users then follow the offline instructions in
[Install BugAtlas](INSTALLATION.md): run `BugAtlas-Setup.exe`, run `sh bugatlas-install.sh`
next to the Linux bundle, or run `bugatlas update --from <bundle>` with
`bugatlas-release.json` next to it.

## 5. Publish the private release (maintainer approval required)

Do this only after a maintainer approves this version and revision. Use your own `gh` login,
which needs write access to the repository.

```sh
test "$(gh api repos/DouglasScholl/BugAtlas --jq .private)" = true || echo "STOP: repository is not private"
gh api repos/DouglasScholl/BugAtlas/git/ref/tags/v$VERSION >/dev/null 2>&1 && echo "STOP: tag v$VERSION already exists"
gh release create "v$VERSION" release/* --repo DouglasScholl/BugAtlas --target "$COMMIT" --title "BugAtlas $VERSION" --prerelease --notes "Private BugAtlas release $VERSION built from $COMMIT. Install with BugAtlas-Setup.exe (Windows) or bugatlas-install.sh (Linux); see docs/INSTALLATION.md."
```

Leave out `--prerelease` for a stable version. Do not use `--draft`, because
`bugatlas update` ignores draft releases.

## 6. Check the published release

```sh
gh release download "v$VERSION" --repo DouglasScholl/BugAtlas --pattern SHA256SUMS --pattern bugatlas-release.json --dir /tmp/check-$VERSION
diff /tmp/check-$VERSION/SHA256SUMS release/SHA256SUMS && echo "assets match"
test "$(gh api repos/DouglasScholl/BugAtlas/commits/v$VERSION --jq .sha)" = "$COMMIT" && echo "tag matches"
```

On a computer with an earlier managed installation, `bugatlas update --check` should report
the new version.

If something is wrong, delete the release **and** its tag before users update:

```sh
gh release delete "v$VERSION" --repo DouglasScholl/BugAtlas --cleanup-tag
```

Then fix the problem and start again from step 1.
