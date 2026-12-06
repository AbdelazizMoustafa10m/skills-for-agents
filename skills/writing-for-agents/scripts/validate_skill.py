"""Local format checks; no managed-cache changes or host activation claims."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
import yaml

PORTABLE = {'name', 'description', 'license', 'compatibility', 'metadata', 'allowed-tools'}
CLAUDE = {'when_to_use', 'argument-hint', 'arguments', 'disable-model-invocation',
          'user-invocable', 'disallowed-tools', 'model', 'effort', 'context', 'agent',
          'background', 'hooks', 'paths', 'shell'}


class UniqueLoader(yaml.SafeLoader):
    """Reject duplicate mapping keys."""


def unique_mapping(loader, node, deep=False):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if not isinstance(key, str):
            raise ValueError('frontmatter mapping keys must be strings')
        if key in result:
            raise ValueError(f'duplicate frontmatter key: {key}')
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)


def validate_skill(directory: Path, host: str = 'portable') -> dict:
    errors, warnings = [], []
    result = {'path': str(directory), 'host': host, 'errors': errors, 'warnings': warnings,
              'activation': 'not tested; format validation does not run a host'}
    try:
        text = (directory / 'SKILL.md').read_text(encoding='utf-8-sig')
        match = re.match(r'\A---\r?\n(.*?)\r?\n---(?:\r?\n|$)', text, re.S)
        if not match:
            raise ValueError('SKILL.md must start with YAML frontmatter')
        front = yaml.load(match.group(1), Loader=UniqueLoader)
        if not isinstance(front, dict):
            raise ValueError('frontmatter must be a mapping')
    except (OSError, UnicodeError, ValueError, yaml.YAMLError) as exc:
        errors.append(str(exc))
        return result
    unknown = set(front) - PORTABLE - (CLAUDE if host == 'claude' else set())
    if unknown:
        errors.append('unsupported fields in this mode: ' + ', '.join(sorted(unknown)))
    name, desc = front.get('name'), front.get('description')
    if host == 'claude' and name is None:
        name = directory.name
        warnings.append('name inferred; portable packages require an explicit name')
    if not isinstance(name, str) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name) or len(name) > 64:
        errors.append('name must be 1-64 lowercase letters/digits with single internal hyphens')
    elif name != directory.name:
        (warnings if host == 'claude' else errors).append('name differs from directory')
    if not isinstance(desc, str) or not desc.strip():
        (warnings if host == 'claude' and desc is None else errors).append('description should be a non-empty string')
    else:
        if len(desc) > 1024:
            (warnings if host == 'claude' else errors).append('description exceeds portable 1024-character limit')
        if host == 'claude' and len(desc + str(front.get('when_to_use', ''))) > 1536:
            warnings.append('Claude discovery text exceeds documented 1536-character listing cap')
        if host == 'codex' and ('<' in desc or '>' in desc):
            warnings.append('managed Codex quick_validate rejects angle brackets; activation is untested')
        if desc.lstrip().startswith('[TODO:'):
            errors.append('unfinished description placeholder')
    if 'compatibility' in front and (not isinstance(front['compatibility'], str) or not 1 <= len(front['compatibility']) <= 500):
        errors.append('compatibility must be a 1-500 character string')
    if 'metadata' in front:
        meta = front['metadata']
        if not isinstance(meta, dict):
            errors.append('metadata must be a mapping')
        elif host == 'portable' and any(not isinstance(v, str) for v in meta.values()):
            errors.append('portable metadata values must be strings')
    if 'license' in front and not isinstance(front['license'], str):
        errors.append('license must be a string')
    if 'allowed-tools' in front and not isinstance(front['allowed-tools'], str):
        if host != 'claude' or not isinstance(front['allowed-tools'], list) or any(not isinstance(v, str) for v in front['allowed-tools']):
            errors.append('allowed-tools must be a string (Claude also accepts a string list)')
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('skill', type=Path, nargs='+')
    parser.add_argument('--host', choices=['portable', 'codex', 'claude'], default='portable')
    args = parser.parse_args()
    results = [validate_skill(path, args.host) for path in args.skill]
    print(json.dumps(results, indent=2))
    return int(any(row['errors'] for row in results))


if __name__ == '__main__':
    raise SystemExit(main())
