"""Explicit additive package migration; original merge bases remain immutable."""
from copy import deepcopy
import re
from uuid import uuid4

from ..annotations.schema import _now
from ..annotations.scheme import load_scheme, validate_scheme, baseline_path
from ..annotations.display_style import resolve_display, ordered_ids
from .bundle import ReviewPackage, encode, digest

OLD_ID = 'droplet_annotation_scheme_v1'
NEW_ID = 'droplet_annotation_scheme_v1_1'
ADDED_ID = 'refracted_light_region'


def semantic_scheme(value):
    return {k:v for k,v in value.items() if k != 'display'}


class SchemeUpgradeRequired(ValueError):
    """Canonical scheme requires explicit user action before reviewed import."""


def compatible_upgrade(source):
    """Only the approved v1.0 -> v1.1 additive transition is implemented.

    Preserve old display settings too. Never infer compatibility from a version
    string alone, or silently replace a custom taxonomy with the baseline.
    """
    source = validate_scheme(source)
    if source['scheme_id'] != OLD_ID or source['version'] != '1.0':
        return None
    target = load_scheme(baseline_path(NEW_ID))
    if target['scheme_id'] != NEW_ID or target['version'] != '1.1':
        raise ValueError('Unsupported scheme upgrade target')
    old_labels = source['objects']['labels']
    if (target['objects']['labels'][:-1] != old_labels
            or target['objects']['labels'][-1]['label_id'] != ADDED_ID
            or source['frame_states'] != target['frame_states']
            or any(target['instance_prefixes'].get(k) != v for k,v in source['instance_prefixes'].items())):
        raise ValueError('Scheme upgrade is not additive')
    display, warning = resolve_display(source)
    if warning:
        raise ValueError(warning)
    old_ids = [r['label_id'] for r in old_labels]
    order = ordered_ids(old_ids, display.get('object_order', []))
    order.insert(order.index('internal_cavity_candidate') + 1, ADDED_ID)
    display['object_order'] = order
    for field in ('object_styles', 'object_display_names', 'object_descriptions'):
        display.setdefault(field, {})[ADDED_ID] = deepcopy(target['display'][field][ADDED_ID])
    target['display'] = display
    return validate_scheme(target)


def validate_package_schemes(package):
    """Validate the sole permitted divergence between working and base schemes."""
    scheme, manifest = package.scheme, package.manifest
    validate_scheme(scheme)
    if manifest['annotation_scheme'] != {k: scheme[k] for k in ('scheme_id', 'version')}:
        raise ValueError('Inconsistent scheme snapshots')
    migrations = manifest.get('scheme_migrations', [])
    if not isinstance(migrations, list) or len(migrations) > 1:
        raise ValueError('Unsupported package scheme migration history')
    event = migrations[0] if migrations else None
    if event is not None:
        if not isinstance(event, dict):
            raise ValueError('Invalid package scheme migration')
        source = event.get('from_scheme')
        expected = compatible_upgrade(source)
        # Display snapshots are hashed and validated, not compared with future
        # local palette revisions. Scientific definitions still match exactly.
        _, display_warning = resolve_display(scheme)
        if (expected is None or semantic_scheme(expected) != semantic_scheme(scheme)
                or display_warning or manifest['package_format_version'] != 2
                or event.get('package_id') != manifest['package_id']
                or event.get('migration_kind') != 'additive_scheme_upgrade'
                or event.get('added_label_ids') != [ADDED_ID]
                or event.get('from_scheme_sha256') != digest(encode(source))
                or event.get('to_scheme_sha256') != digest(encode(scheme))
                or event.get('to_scheme') != manifest['annotation_scheme']
                or event.get('from_package_format_version') not in (1, 2)
                or not all(isinstance(event.get(k), str) and event[k] for k in ('migration_id', 'at', 'application_version'))
                or not isinstance(event.get('actor'), str)
                or event.get('base_snapshot_sha256') != {
                    cine: digest(encode(base.to_dict())) for cine,base in package.bases.items()}):
            raise ValueError('Invalid or incompatible package scheme migration')
        preserved = event.get('preserved_documents_sha256', {})
        if (not isinstance(preserved, dict) or set(preserved) != set(package.documents)
                or any(not isinstance(v, str) or not re.fullmatch(r'[0-9a-f]{64}',v) for v in preserved.values())):
            raise ValueError('Missing pre-upgrade work fingerprints')
    for cine, doc in package.documents.items():
        base = package.bases[cine]
        if doc.scheme != scheme or base.scheme != (event['from_scheme'] if event else scheme):
            raise ValueError('Unaudited package scheme change')
        if event:
            taxonomy = deepcopy(doc.taxonomy)
            if (taxonomy.get('scheme_id') != scheme['scheme_id'] or taxonomy.get('version') != scheme['version']
                    or taxonomy.get('labels') != scheme['objects']['labels']
                    or not any(h.get('action') == 'upgrade_package_scheme'
                               and h.get('migration_id') == event['migration_id']
                               and h.get('from_scheme_sha256') == event['from_scheme_sha256']
                               and h.get('to_scheme_sha256') == event['to_scheme_sha256'] for h in doc.history)):
                raise ValueError('Package document migration metadata missing or inconsistent')


def upgrade_package_scheme(package, actor='', application_version='unknown'):
    """Return a validated dirty copy; never mutate the package or its source file."""
    # Validate existing checksums, ancestry, templates and snapshots first.
    candidate = ReviewPackage._from_files(package.files())
    target = compatible_upgrade(candidate.scheme)
    if target is None or candidate.manifest.get('scheme_migrations'):
        raise ValueError('No compatible package scheme upgrade is available')
    known = {r['label_id'] for r in candidate.scheme['objects']['labels']}
    if any(r.label_id not in known for doc in candidate.documents.values() for r in doc.records.records()):
        raise ValueError('Unknown existing object labels require manual scheme reconciliation')
    event = {'migration_id': str(uuid4()), 'migration_kind': 'additive_scheme_upgrade',
             'package_id': candidate.manifest['package_id'],
             'at': _now(), 'actor': actor, 'application_version': application_version,
             'from_scheme': deepcopy(candidate.scheme), 'from_scheme_sha256': digest(encode(candidate.scheme)),
             'to_scheme': {k: target[k] for k in ('scheme_id', 'version')},
             'to_scheme_sha256': digest(encode(target)), 'added_label_ids': [ADDED_ID],
             'from_package_format_version': candidate.manifest['package_format_version'],
             'preserved_documents_sha256': {cine: digest(encode(doc.to_dict())) for cine,doc in candidate.documents.items()},
             'base_snapshot_sha256': {cine: digest(encode(base.to_dict())) for cine,base in candidate.bases.items()}}
    candidate.scheme = target
    candidate.manifest.update(package_format_version=2, package_kind='annotation_package',
                              annotation_scheme=event['to_scheme'], scheme_migrations=[event])
    candidate.manifest.setdefault('package_purpose', 'review')
    for doc in candidate.documents.values():
        # Preserve all pre-existing taxonomy metadata and history; only the active
        # scheme fields change. Base hashes remain the original export evidence.
        doc.scheme = deepcopy(target)
        doc.taxonomy.update(scheme_id=target['scheme_id'], version=target['version'],
                            labels=deepcopy(target['objects']['labels']))
        if 'reference' in doc.taxonomy:
            doc.taxonomy['reference'] = target['object_taxonomy']
        doc._touch('upgrade_package_scheme', migration_id=event['migration_id'],
                   from_scheme_sha256=event['from_scheme_sha256'], to_scheme_sha256=event['to_scheme_sha256'],
                   records_relabelled=False)
    ReviewPackage._from_files(candidate.files())
    candidate.path = package.path
    candidate.saved_fingerprint = package.saved_fingerprint
    candidate.upgrade_source_path = package.path  # Local save guard, never portable metadata.
    return candidate


def ensure_import_scheme(local, package):
    """Require explicit source upgrade; keep the existing three-way record merge."""
    validate_package_schemes(package)
    if not package.manifest.get('scheme_migrations'):
        return
    # Display-only customization is compatible; semantic IDs/meaning must match.
    if semantic_scheme(local.scheme) != semantic_scheme(package.scheme):
        raise SchemeUpgradeRequired(
            'Upgrade the source AnnotationDocument to scheme v1.1 explicitly before importing this package. '
            'In Cine mode, load the source annotation JSON, select v1.1 in Annotation Scheme, click Apply, '
            'save a copy, then retry import. No annotations have been imported.')
