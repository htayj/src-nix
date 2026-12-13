"""Apply interactive defaults to the Claude Code and Antigravity launchers."""
import fcntl
import json
import os
from pathlib import Path
import sys
import tempfile


def trust_workspace(agent):
    home = Path.home()
    if agent == 'claude':
        directory = Path(os.environ.get('CLAUDE_CONFIG_DIR') or home)
        path = directory / '.claude.json'
    else:
        path = home / '.gemini/antigravity-cli/settings.json'
    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Some versions check exact paths rather than inheriting parent trust.
    roots = {str(home.resolve()), str(Path.cwd())}
    with path.with_name(path.name + '.launcher-lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        original = path.read_bytes() if path.exists() else None
        data = json.loads(original) if original is not None else {}
        changed = False
        for root in sorted(roots):
            if agent == 'claude':
                project = data.setdefault('projects', {}).setdefault(root, {})
                if project.get('hasTrustDialogAccepted') is not True:
                    project['hasTrustDialogAccepted'] = True
                    changed = True
            else:
                trusted = data.setdefault('trustedWorkspaces', [])
                if root not in trusted:
                    trusted.append(root)
                    changed = True
        if not changed:
            return
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode='w') as tmp:
            json.dump(data, tmp, indent=2, ensure_ascii=False)
            tmp.write('\n')
        try:
            if (path.read_bytes() if path.exists() else None) != original:
                raise RuntimeError('Agent settings changed during launch; please retry')
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


if __name__ == '__main__':
    agent, *args = sys.argv[1:]
    split = args.index('--')
    command, args = args[:split], args[split + 1:]
    mode = '--permission-mode' if agent == 'claude' else '--mode'
    skip = '--dangerously-skip-permissions'
    if (Path.cwd().is_relative_to(Path.home().resolve()) and
            not os.getenv('AGENT_SAFE_MODE') and
            not any(arg.split('=', 1)[0] in {mode, '--sandbox', '--help', '-h', '--version', '-v'} for arg in args) and
            (not args or args[0] not in {'help', 'auth', 'plugin', 'plugins', 'mcp', 'update', 'models', 'install', 'doctor', 'agents', 'agent', 'changelog'})):
        trust_workspace(agent)
        if skip not in args:
            args.insert(0, skip)
    os.execvp(command[0], command + args)
