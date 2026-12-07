"""Versioned optical-feature semantics, compatibility and frozen resources."""
import ast
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from droplet_vision.annotations.scheme import load_scheme, baseline_path, validate_scheme, apply_document_scheme, suggest_instance_name
from droplet_vision.annotations.taxonomy import default_taxonomy_path, load_taxonomy
from droplet_vision.annotations.display_style import resolve_display, label_color
from droplet_vision.annotations import AnnotationDocument, AnnotationRecord
from droplet_vision.enums import ObjectType

NEW='refracted_light_region'
ORDER=['parent_droplet','internal_cavity_candidate',NEW,'daughter_droplet','flame','support_structure','soot']

class RefractionSchemeTests(unittest.TestCase):
    def test_new_default_and_frozen_v10_registry(self):
        old=load_scheme(baseline_path('droplet_annotation_scheme_v1'));new=load_scheme()
        self.assertEqual(new['version'],'1.1');self.assertEqual(old['version'],'1.0')
        self.assertEqual(len(old['objects']['labels']),6)
        self.assertEqual(new['objects']['labels'][:6],old['objects']['labels'])
        self.assertEqual(new['objects']['labels'][-1]['label_id'],NEW)
        self.assertEqual([x.value for x in ObjectType], [r['label_id'] for r in new['objects']['labels']])
        self.assertEqual([x.label_id for x in load_taxonomy(default_taxonomy_path())],list(x.value for x in ObjectType))
        self.assertEqual(new['frame_states'],old['frame_states'])
        self.assertEqual(new['display']['object_order'],ORDER)
        for key,style in old['display']['object_styles'].items():self.assertEqual(new['display']['object_styles'][key],style)
        self.assertEqual(new['display']['daughter_palette'],old['display']['daughter_palette'])
        row=new['objects']['labels'][-1]
        self.assertEqual(row['group'],'Optical feature');self.assertEqual(row['allowed_geometry_types'],['polygon'])
        self.assertEqual(new['instance_prefixes'][NEW],'Refraction')
        self.assertEqual(new['display']['object_display_names'][NEW],{'en_US':'Refracted light region','zh_CN':'折射透光'})
        self.assertEqual(label_color(resolve_display(new,True)[0],NEW),'#39BFD4')
        self.assertNotIn(NEW,resolve_display(old,True)[0]['object_order'])

    def test_version_specific_validation_rejects_semantic_tampering(self):
        for identity in ('droplet_annotation_scheme_v1','droplet_annotation_scheme_v1_1'):
            old=load_scheme(baseline_path(identity));self.assertEqual(validate_scheme(old),old)
            for field,value in [('version','9.9'),('scheme_id','unknown')]:
                bad=deepcopy(old);bad[field]=value
                with self.assertRaises(ValueError):validate_scheme(bad)
        old=load_scheme(baseline_path('droplet_annotation_scheme_v1'))
        old['objects']['labels'].append(load_scheme()['objects']['labels'][-1])
        with self.assertRaises(ValueError):validate_scheme(old)

    def test_document_defaults_legacy_load_and_explicit_upgrade_without_relabel(self):
        doc=AnnotationDocument('cine','x.cine',12,5,64,64)
        self.assertEqual(doc.scheme['version'],'1.1')
        doc.scheme=load_scheme(baseline_path('droplet_annotation_scheme_v1'))
        cavity=AnnotationRecord('cine',0,'internal_cavity_candidate','polygon',{'points':[[2,2],[12,2],[12,12]]})
        doc.add_record(cavity)
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'old.json';doc.save(path);data=path.read_bytes()
            loaded=AnnotationDocument.load(path)
            self.assertEqual(loaded.scheme['version'],'1.0');self.assertFalse(loaded.dirty)
            self.assertEqual(path.read_bytes(),data)
            before=[r.to_dict() for r in loaded.records.records()]
            apply_document_scheme(loaded,load_scheme())
            self.assertEqual([r.to_dict() for r in loaded.records.records()],before)
            self.assertEqual(loaded.history[-1]['previous_scheme']['version'],'1.0')
            self.assertFalse(loaded.history[-1]['records_relabelled'])
            self.assertEqual(loaded.frame_state_records,())
            loaded.save(Path(directory)/'upgraded.json');self.assertEqual(path.read_bytes(),data)
        legacy=doc.to_dict();legacy.pop('scheme')
        self.assertEqual(AnnotationDocument.from_dict(legacy).scheme,{})

    def test_v11_package_export_import_and_v10_legacy_package(self):
        from test_review_package import fixture
        from droplet_vision.review_package import export_package,AnnotationPackage,merge_review
        from droplet_vision.schema import FrameResult
        doc,_,_,pixels,_=fixture()
        for version,ext in [('1.0','.dvrpkg'),('1.1','.dvapkg')]:
            doc.scheme=load_scheme(baseline_path('droplet_annotation_scheme_v1' if version=='1.0' else 'droplet_annotation_scheme_v1_1'))
            package=export_package([{'document':doc,'targets':[10],'get_frame':lambda i:pixels.copy(),
                        'get_metadata':lambda i:FrameResult(doc.cine_id,i)}],doc.scheme,context=0)
            if version=='1.0':
                package.manifest['package_format_version']=1
                package.manifest.pop('package_kind');package.manifest.pop('package_purpose')
            with tempfile.TemporaryDirectory() as directory:
                path=Path(directory)/('roundtrip'+ext);package.save(path)
                loaded=AnnotationPackage.open(path)
                self.assertEqual(loaded.scheme,doc.scheme)
                if version=='1.0':
                    self.assertEqual(len(loaded.scheme['objects']['labels']),6)
                else:
                    local_before=doc.to_dict()
                    added=AnnotationRecord(doc.cine_id,10,NEW,'polygon',{'points':[[4,4],[10,4],[10,10]]},attributes={'instance_name':'Refraction_01'})
                    loaded.documents[doc.cine_id].add_record(added);loaded.save(path)
                    returned=AnnotationPackage.open(path);result,conflicts=merge_review(doc,returned)
                    self.assertFalse(conflicts);self.assertEqual(doc.to_dict(),local_before)
                    self.assertEqual(result.record_layers[added.annotation_id],'reviewed')
                    self.assertEqual(result.records.get(added.annotation_id).label_id,NEW)
                    self.assertEqual(returned.frames,package.frames)

    def test_names_are_optional_and_incremented_independently(self):
        doc=AnnotationDocument('cine','x.cine',12,5,64,64);prefixes=load_scheme()['instance_prefixes']
        self.assertEqual(suggest_instance_name(doc,0,NEW,prefixes),'Refraction_01')
        doc.add_record(AnnotationRecord('cine',0,NEW,'polygon',{'points':[[2,2],[10,2],[10,10]]},attributes={'instance_name':'Refraction_01'}))
        self.assertEqual(suggest_instance_name(doc,0,NEW,prefixes),'Refraction_02')

    def test_windows_spec_collects_both_versions_and_frozen_loader(self):
        root=Path(__file__).resolve().parents[1]
        tree=ast.parse((root/'packaging/DropletVision.spec').read_text(encoding='utf-8'))
        # Execute the actual resource-collection loops without invoking PyInstaller.
        env={'root':root,'datas':[]}
        for node in tree.body:
            if isinstance(node,ast.For):exec(compile(ast.Module(body=[node],type_ignores=[]),'<spec resources>','exec'),env)
        collected={Path(source).name for source,_ in env['datas']}
        for name in ('default_taxonomy.json','default_taxonomy_v1_1.json','droplet_annotation_scheme_v1.json','droplet_annotation_scheme_v1_1.json'):
            self.assertIn(name,collected)
        import droplet_vision.annotations.scheme as module
        with tempfile.TemporaryDirectory() as directory:
            import shutil
            bundle=Path(directory);shutil.copytree(root/'configs',bundle/'configs')
            with patch.object(sys,'frozen',True,create=True),patch.object(sys,'_MEIPASS',str(bundle),create=True),patch.object(module,'CONFIG_DIR',bundle/'configs/annotations'):
                self.assertEqual(load_scheme()['version'],'1.1')
                self.assertTrue(default_taxonomy_path().is_relative_to(bundle))
                self.assertEqual(load_scheme(baseline_path('droplet_annotation_scheme_v1'))['version'],'1.0')
