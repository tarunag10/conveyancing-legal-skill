# Install EW Conveyancing Legal

The repository was renamed from `conveyancing-legal-skill`. The marketplace identifier and display name below remain unchanged for compatibility with existing installations.

A GitHub URL in a normal chat is a link to source, not a plugin installation. Your host needs to load the package through its own installation feature. This repository does not contain another person's private ChatGPT installation, conversations, matter evidence, or private lender materials. Have the maintainer's permission before use; the [repository licence](../LICENSE) applies.

## ChatGPT desktop and Codex

In a terminal with a current Codex CLI, add the repository marketplace:

```sh
codex plugin marketplace add tarunag10/ew-conveyancing-legal
```

In ChatGPT desktop, open **Plugins**, select **Conveyancing Legal Skill**, choose **ew-conveyancing-legal**, and select **Install**. This is a local install, not web/mobile distribution. Start a new chat. If the current Codex CLI provides `codex plugin add`, the CLI equivalent after registering the marketplace is:

```sh
codex plugin add ew-conveyancing-legal@conveyancing-legal-skill
```

The two terminal commands can be joined with `&&` in Bash, Zsh or PowerShell 7. For existing installations, refresh the marketplace with `codex plugin marketplace upgrade conveyancing-legal-skill`, then follow your client's update controls and start a new session. See the [OpenAI marketplace guide](https://developers.openai.com/plugins/build/plugins).

## Claude Code

On Claude Code v2.1.292 or later, review the source, then run this single command in a terminal:

```sh
claude plugin install ew-conveyancing-legal --marketplace tarunag10/ew-conveyancing-legal
```

On older versions that support plugins, use the two native commands below:

```sh
claude plugin marketplace add tarunag10/ew-conveyancing-legal
claude plugin install ew-conveyancing-legal@conveyancing-legal-skill
```

Run `claude plugin list` and start a new Claude Code session. This does not install it on the person's claude.ai account. See the [Claude Code install guide](https://code.claude.com/docs/en/plugins/install).

## Gemini CLI

With Gemini CLI and Git installed, run in a terminal outside an interactive Gemini session:

```sh
gemini extensions install https://github.com/tarunag10/ew-conveyancing-legal
```

Review the native consent prompt, then start a new session. Check `gemini extensions list` and later use `gemini extensions update ew-conveyancing-legal`. The package includes the shared skills directory and `GEMINI.md`; it does not install into the Gemini consumer app. See [Gemini CLI's extension guide](https://geminicli.com/docs/extensions/reference/).

## Cursor

On a Cursor client that supports importing plugins from a GitHub repository, open its plugin search and paste `https://github.com/tarunag10/ew-conveyancing-legal`, then review and install **EW Conveyancing Legal**. If that import is unavailable under your client or plan, open a local public checkout and use its existing project rules. See [Cursor's plugin distribution overview](https://cursor.com/blog/marketplace) and [a published example of repository import](https://developers.openai.com/learn/developers-codex-plugin).

## ChatGPT web or mobile

A personal/private ChatGPT installation is not transferred to another account by pasting the repository or opening its private plugin link. For native installation across accounts, use one of these supported routes, subject to access:

- **Public Plugins Directory:** a maintainer submits the public package for OpenAI review. After approval and listing, an eligible user can open the actual listing and select Install. A GitHub merge does not submit or list it. See [OpenAI's submission guide](https://developers.openai.com/plugins/deploy/submission).
- **Managed workspace:** an eligible workspace admin can [import the approved GitHub source](https://learn.chatgpt.com/docs/enterprise/plugin-management) and make it available within that workspace. This is not a public listing.
- **Personal creation/testing:** if the tester has a supported private plugin ZIP upload surface, they can upload their own public-source package. A maintainer can prepare a ZIP from a reviewed public commit and give it to an authorised tester. If the tester has neither an available upload surface nor access to a listing or managed workspace, use the desktop route above.

None of the routes install by pasting a URL into a chat. If a host does not support this package, use a local checkout and explicitly ask the agent to read its `SKILL.md` and the referenced files. Keep the directory structure intact; the entry point alone is not the complete skill. Existing assistants should not be pointed at live client files to test installation. Use a fictional matter, and treat optional local Python features as available only where the host has an authorised executor and the required dependencies.
