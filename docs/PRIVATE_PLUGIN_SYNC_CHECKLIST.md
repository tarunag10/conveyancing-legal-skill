# Private ChatGPT plugin sync checklist

The public GitHub source and the separately distributed private ChatGPT plugin are different channels. A GitHub commit, merge or tag does **not** update an installed private plugin. Record evidence for each step; never claim a sync before reading the installed version back.

## Release identity

- [ ] Source commit and tag: `________________`
- [ ] Source `plugin.json`, `.codex-plugin/plugin.json` and `pyproject.toml` all show the same version.
- [ ] Released ZIP filename and SHA-256: `________________`
- [ ] GitHub release URL: `________________`

## Package the same approved source

- [ ] Build the private plugin from the tagged source, not from an edited working tree.
- [ ] Confirm the plugin package contains the canonical `SKILL.md`, specialist skills and the reference files they link.
- [ ] Exclude client documents, private lender correspondence, bank details and any material that is not approved for this distribution.
- [ ] Confirm the package version matches the source version before uploading.

## Install and read back

- [ ] Install or update the private plugin through the approved distribution channel.
- [ ] Read back the installed plugin identifier, version and skill list.
- [ ] Open at least one changed specialist route and confirm its referenced files are present.
- [ ] Record the installed version and date in `docs/GITHUB_PLUGIN_SYNC_STATUS.md`.

## Verification and limits

- [ ] Run the public source tests and validator on the tagged commit before the sync.
- [ ] Confirm the plugin UI/API does not expose a different or stale version.
- [ ] Record any platform-specific limitation; an installed copy is not proof of host UI availability.
- [ ] No solicitor approval, lender approval or legal verification is inferred from a successful sync.

## Sign-off

| Role | Name | Date | Decision / limits |
|---|---|---|---|
| Technical release |  |  |  |
| Legal reviewer |  |  |  |

A completed checklist records distribution only. It is not legal sign-off.
