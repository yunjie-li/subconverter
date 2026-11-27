"""Finalize the private purpose-tagged profile after per-target protocol conversion."""
import json
import re

import yaml


PURPOSE_TAG = re.compile(r'^(?P<flags>(?:[🇦-🇿]{2}\s*)*)\[(?:DAILY|QUALITY|AI|AI-REGION|MEDIA|EMBY|BACKUP|AI-LAST)\]\s*')
REQUIRED_GROUPS = {'日常自动', '海外AI', 'AI自动', 'WM_EMBY'}
LOON_OPTION = re.compile(r'^(?:url|interval|max-timeout|tolerance|img-url|policy-select-name|algorithm)=')


def canonical_nodes(nodes, group_names):
    """Merge identical tagged connection definitions and retain all role references."""
    identities = {}
    aliases = {}
    reserved = set(group_names) | {'DIRECT', 'REJECT'}
    reserved.update(name for name, _ in nodes if not PURPOSE_TAG.match(name))
    kept = {}
    for name, spec in nodes:
        tag = PURPOSE_TAG.match(name)
        if not tag:
            kept[name] = spec
            continue
        identity = json.dumps(spec, sort_keys=True, ensure_ascii=False)
        if identity not in identities:
            base = (tag['flags'] + name[tag.end():]).strip() or name
            unique = base
            suffix = 1
            while unique in reserved:
                suffix += 1
                unique = f'{base} ({suffix})'
            reserved.add(unique)
            identities[identity] = unique
            kept[unique] = spec
        aliases[name] = identities[identity]
    return kept, aliases


def finalize_members(groups, aliases):
    """Keep unavailable manual options explicit and skip empty tiers in automatic chains."""
    def available(member, seen):
        if member == 'REJECT' or member in seen:
            return False
        if member not in groups:
            return True
        return any(available(child, seen | {member}) for child in groups[member][1])

    result = {}
    for name, (kind, members) in groups.items():
        if kind != 'select':
            members = [m for m in members if available(m, {name})]
        result[name] = list(dict.fromkeys(aliases.get(m, m) for m in members)) or ['REJECT']
    return result


def clash(body):
    if not all(name.encode() in body for name in REQUIRED_GROUPS):
        return body
    profile = yaml.safe_load(body)
    entries = profile.get('proxy-groups', [])
    groups = {g['name']: (g['type'], g.get('proxies', [])) for g in entries}
    if not REQUIRED_GROUPS.issubset(groups):
        return body
    nodes = [(p['name'], {k: v for k, v in p.items() if k != 'name'}) for p in profile['proxies']]
    kept, aliases = canonical_nodes(nodes, groups)
    profile['proxies'] = [dict(spec, name=name) for name, spec in kept.items()]
    members = finalize_members(groups, aliases)
    for item in entries:
        item['proxies'] = members[item['name']]
    return yaml.safe_dump(profile, allow_unicode=True, sort_keys=False, width=4096).encode()


def loon(body):
    lines = body.decode('utf-8-sig').splitlines(keepends=True)
    nodes, groups, options, row_names = [], {}, {}, {}
    section = ''
    for row, line in enumerate(lines):
        stripped = line.strip()
        if re.fullmatch(r'\[[^\]]+\]', stripped):
            section = stripped.lower()
            continue
        name, sep, value = stripped.partition(' = ')
        if not sep or section not in {'[proxy]', '[proxy group]'}:
            continue
        row_names[row] = (section, name)
        if section == '[proxy]':
            nodes.append((name, value))
        else:
            kind, *parts = [p.strip() for p in value.split(',')]
            groups[name] = (kind, [p for p in parts if not LOON_OPTION.match(p)])
            options[name] = [p for p in parts if LOON_OPTION.match(p)]
    if not REQUIRED_GROUPS.issubset(groups):
        return body
    kept, aliases = canonical_nodes(nodes, groups)
    members = finalize_members(groups, aliases)
    for row, (section, name) in row_names.items():
        if section == '[proxy]':
            canonical = aliases.get(name, name)
            spec = kept.pop(canonical, None)
            lines[row] = '' if spec is None else f'{canonical} = {spec}\n'
        else:
            parts = [groups[name][0], *members[name], *options[name]]
            lines[row] = name + ' = ' + ','.join(parts) + '\n'
    return ''.join(lines).encode()
