"""Audited additive upgrade preserves work and immutable three-way merge bases."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_review_package import fixture
from droplet_vision.annotations import AnnotationRecord
from droplet_vision.annotations.frame_state import FrameStateRecord
from droplet_vision.annotations.scheme import load_scheme, baseline_path, apply_document_scheme
from droplet_vision.review_package import AnnotationPackage, export_package, merge_review, review_decision
from droplet_vision.review_package.bundle import encode, digest
from droplet_vision.review_package.scheme_upgrade import (
    compatible_upgrade, upgrade_package_scheme, SchemeUpgradeRequired)
from droplet_vision.schema import FrameResult


def legacy_work():
    local, parent, state, pixels, _ = fixture()
    local.scheme = load_scheme(baseline_path('droplet_annotation_scheme_v1'))
    rod = AnnotationRecord(local.cine_id, 10, 'support_structure', 'polygon',
                           {'points': [[20,2],[22,2],[22,24],[20,24]]}, attributes={'instance_name':'SupportRod_01'})
    local.add_record(rod)
    template = local.support_template_from([rod.annotation_id])
    template['support_structure']['apply_entire_cine'] = True
    local.replace_cine_templates(template)
    package = export_package([{'document':local, 'targets':[10,14], 'get_frame':lambda i:pixels,
        'get_metadata':lambda i:FrameResult(local.cine_id,i,timestamp_time64=1234567890123456789+i,
                                           timestamp_s=i*.001)}], local.scheme, context=1)
    remote = package.documents[local.cine_id]
    # A partly completed package has both retained history and new work.
    cavity = AnnotationRecord(local.cine_id,14,'internal_cavity_candidate','polygon',
        {'points':[[4,4],[10,4],[10,10]]},attributes={'instance_name':'Cavity_01'})
    remote.add_record(cavity)
    remote.transition(deactivate=[cavity.annotation_id])
    derived = remote.derive(cavity.annotation_id, geometry={'points':[[4,4],[11,4],[10,10]]})
    remote.add_record(derived)
    state = FrameStateRecord(local.cine_id,14,state_ids=('bubble_growth',),uncertain=True,notes='Inspect optical structure')
    remote.add_frame_state(state); remote.activate_frame_state(14,state.record_id)
    template = remote.support_template_from([rod.annotation_id])
    template['support_structure']['enabled'] = True
    remote.replace_support_templates(template)
    remote.replace_support_templates(remote.with_support_translation(14, {'dx':1,'dy':-1}))
    review_decision(package, local.cine_id, 'object', parent.annotation_id, 'accepted')
    package.review['frame_notes'][local.cine_id+':14'] = 'Keep this note'
    package.review['reviewed_frames'].append([local.cine_id,14])
    return local, parent, package


class PackageSchemeUpgradeTests(unittest.TestCase):
    def test_preserves_work_history_progress_templates_pixels_and_base_hashes(self):
        local, _, package = legacy_work()
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/'partly-annotated.dvapkg'; package.save(source)
            original_bytes = source.read_bytes()
            before = {cine:d.to_dict() for cine,d in package.documents.items()}
            bases = {cine:encode(d.to_dict()) for cine,d in package.bases.items()}
            upgraded = upgrade_package_scheme(package, 'Tester', 'test-version')
            self.assertFalse(package.dirty); self.assertTrue(upgraded.dirty)
            self.assertTrue(upgraded.upgrade_needs_save_as)
            self.assertEqual(package.scheme['version'],'1.0')
            self.assertEqual(upgraded.scheme['version'],'1.1')
            self.assertEqual(upgraded.review,package.review)
            for key in ('frames','photometric','source_cines','base_annotation_documents','package_id','package_status'):
                self.assertEqual(upgraded.manifest[key], package.manifest[key])
            self.assertEqual(upgraded.frames,package.frames)
            for cine, value in before.items():
                after = upgraded.documents[cine].to_dict()
                for key in value.keys()-{'scheme','taxonomy','history','updated_at'}:
                    self.assertEqual(after[key],value[key],key)
                self.assertEqual(after['history'][:-1],value['history'])
                self.assertEqual(after['history'][-1]['action'],'upgrade_package_scheme')
                self.assertEqual(encode(upgraded.bases[cine].to_dict()),bases[cine])
                self.assertEqual(upgraded.progress(cine),package.progress(cine))
            with self.assertRaisesRegex(ValueError,'preserve the original'):
                upgraded.save(source)
            self.assertEqual(source.read_bytes(),original_bytes)
            saved = Path(tmp)/'upgraded.dvapkg'; upgraded.save(saved)
            self.assertFalse(upgraded.dirty); self.assertFalse(upgraded.upgrade_needs_save_as)
            opened = AnnotationPackage.open(saved)
            self.assertEqual(opened.manifest['scheme_migrations'],upgraded.manifest['scheme_migrations'])
            self.assertEqual(opened.documents[local.cine_id].to_dict(),upgraded.documents[local.cine_id].to_dict())
            self.assertNotEqual(opened.files()['checksums/sha256.json'],package.files()['checksums/sha256.json'])
            self.assertEqual(source.read_bytes(),original_bytes)

    def test_new_label_save_reopen_explicit_canonical_upgrade_and_conflicts(self):
        local, parent, package = legacy_work()
        upgraded = upgrade_package_scheme(package)
        remote = upgraded.documents[local.cine_id]
        new = AnnotationRecord(local.cine_id,14,'refracted_light_region','polygon',
            {'points':[[12,12],[18,12],[18,18]]},attributes={'instance_name':'Refraction_01'})
        remote.add_record(new)
        local_before = local.to_dict()
        with self.assertRaisesRegex(SchemeUpgradeRequired,'source AnnotationDocument'):
            merge_review(local,upgraded)
        self.assertEqual(local.to_dict(),local_before)
        apply_document_scheme(local,load_scheme())
        # Concurrent local edit retains the original conflict contract.
        changed = local.derive(parent.annotation_id,geometry={'points':[[3,3],[18,3],[15,15]]})
        local.add_record(changed); local.transition(deactivate=[parent.annotation_id])
        before = local.to_dict()
        merged, conflicts = merge_review(local,upgraded)
        self.assertTrue(conflicts)
        self.assertEqual(local.to_dict(),before)
        self.assertEqual(merged.record_layers[new.annotation_id],'reviewed')
        merged, _ = merge_review(local,upgraded,{c['conflict_id']:'both' for c in conflicts})
        self.assertEqual(merged.records.get(parent.annotation_id).to_dict(),parent.to_dict())
        self.assertEqual(merged.cine_templates,local.cine_templates)
        self.assertEqual(merged.active_frame_state_records,local.active_frame_state_records)
        self.assertTrue(any(h['action']=='import_package_scheme_migration' for h in merged.history))
        self.assertTrue(any(h['action']=='import_package_support_template_candidate' for h in merged.history))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'returned.dvapkg'; upgraded.save(path)
            opened = AnnotationPackage.open(path)
            self.assertEqual(opened.documents[local.cine_id].records.get(new.annotation_id).to_dict(),new.to_dict())
            self.assertEqual(len(opened.scheme['objects']['labels']),7)
            result, _ = merge_review(local,opened,{c['conflict_id']:'local' for c in conflicts})
            self.assertIn(changed.annotation_id,result.active_annotation_ids)

    def test_compatibility_is_explicit_additive_and_preserves_display(self):
        old = load_scheme(baseline_path('droplet_annotation_scheme_v1'))
        old['display']['object_styles']['parent_droplet']['color'] = '#112233'
        target = compatible_upgrade(old)
        self.assertEqual(target['display']['object_styles']['parent_droplet']['color'],'#112233')
        self.assertEqual(target['frame_states'],old['frame_states'])
        self.assertEqual(target['objects']['labels'][:6],old['objects']['labels'])
        self.assertIsNone(compatible_upgrade(load_scheme()))
        custom = deepcopy(old); custom.update(scheme_id='custom',status='custom')
        self.assertIsNone(compatible_upgrade(custom))
        old['objects']['labels'][0]['display_name'] = 'Changed meaning'
        with self.assertRaises(ValueError): compatible_upgrade(old)

    def test_no_silent_or_forged_migration_even_with_recomputed_checksums(self):
        _, _, package = legacy_work()
        for tamper in ('missing_event','wrong_hash','wrong_source','changed_base','missing_history','wrong_taxonomy'):
            with self.subTest(tamper=tamper):
                upgraded = upgrade_package_scheme(package)
                event = upgraded.manifest['scheme_migrations'][0]
                doc = next(iter(upgraded.documents.values()))
                if tamper == 'missing_event': upgraded.manifest.pop('scheme_migrations')
                elif tamper == 'wrong_hash': event['to_scheme_sha256'] = '0'*64
                elif tamper == 'wrong_source': event['from_scheme'] = deepcopy(upgraded.scheme)
                elif tamper == 'changed_base': next(iter(upgraded.bases.values())).scheme = deepcopy(upgraded.scheme)
                elif tamper == 'missing_history': doc.history.pop()
                else: doc.taxonomy['version'] = '1.0'
                with self.assertRaises(ValueError): AnnotationPackage._from_files(upgraded.files())

    def test_legacy_file_upgrades_to_v2_without_overwriting_or_partial_save(self):
        _, _, package = legacy_work()
        package.manifest.update(package_format_version=1,package_kind='review_package')
        package.manifest.pop('package_purpose')
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/'legacy.dvrpkg';package.save(source);old=source.read_bytes()
            upgraded = upgrade_package_scheme(AnnotationPackage.open(source))
            self.assertEqual(upgraded.manifest['package_format_version'],2)
            self.assertEqual(upgraded.manifest['scheme_migrations'][0]['from_package_format_version'],1)
            dest = Path(tmp)/'upgraded.dvapkg'
            with patch('droplet_vision.review_package.bundle.os.replace',side_effect=OSError('disk error')):
                with self.assertRaises(OSError): upgraded.save(dest)
            self.assertFalse(dest.exists());self.assertTrue(upgraded.dirty)
            self.assertEqual(source.read_bytes(),old)
            self.assertFalse(list(Path(tmp).glob('.review-*')))
            upgraded.save(dest);self.assertFalse(upgraded.dirty)
            self.assertEqual(source.read_bytes(),old)

    def test_all_cines_migrate_together_and_raw_only_base_stays_empty(self):
        from test_uniform_annotation_package import empty_package
        local, pixels, _ = empty_package()
        scheme = load_scheme(baseline_path('droplet_annotation_scheme_v1'))
        from droplet_vision.annotations import AnnotationDocument
        others = [local, AnnotationDocument('second','second.cine',123,100,16,16)]
        for doc in others: doc.scheme = deepcopy(scheme)
        package = export_package([{'document':doc,'targets':[0,99], 'get_frame':lambda i:pixels,
            'get_metadata':lambda i:FrameResult('unused',i)} for doc in others],scheme,context=0)
        upgraded = upgrade_package_scheme(package)
        for cine,doc in upgraded.documents.items():
            self.assertEqual(doc.scheme['version'],'1.1')
            self.assertEqual(upgraded.progress(cine),(2,0,2))
            self.assertFalse(upgraded.bases[cine].records.records())
            self.assertEqual(upgraded.bases[cine].scheme['version'],'1.0')
        AnnotationPackage._from_files(upgraded.files())

    def test_unpacked_upgrade_cannot_write_inside_original_folder(self):
        _, _, package = legacy_work()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/'old-folder'; package.save(folder,folder=True)
            before = {p.relative_to(folder):p.read_bytes() for p in folder.rglob('*') if p.is_file()}
            upgraded = upgrade_package_scheme(AnnotationPackage.open(folder))
            with self.assertRaisesRegex(ValueError,'preserve the original'):
                upgraded.save(folder/'new.dvapkg')
            self.assertEqual({p.relative_to(folder):p.read_bytes() for p in folder.rglob('*') if p.is_file()},before)
            upgraded.save(Path(tmp)/'new.dvapkg')
            self.assertEqual(AnnotationPackage.open(folder).scheme['version'],'1.0')

    def test_saved_migration_does_not_depend_on_later_local_palette_revisions(self):
        _, _, package = legacy_work()
        upgraded = upgrade_package_scheme(package)
        later = load_scheme()
        later['display']['object_styles']['refracted_light_region']['color'] = '#112233'
        with patch('droplet_vision.review_package.scheme_upgrade.load_scheme',return_value=later):
            reopened = AnnotationPackage._from_files(upgraded.files())
        self.assertEqual(reopened.scheme,upgraded.scheme)
