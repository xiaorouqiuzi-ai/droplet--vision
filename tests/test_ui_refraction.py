"""Exercise the new label through the existing editor, history and packages."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from test_ui_main_window import QT_AVAILABLE, wait_for
from test_ui_annotation_tools import EditorReader
from test_refraction_scheme import NEW, ORDER
from droplet_vision.annotations.scheme import load_scheme, baseline_path

if QT_AVAILABLE:
    from PySide6.QtCore import Qt, QSettings
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QMessageBox
    from droplet_vision.ui import i18n
    from droplet_vision.ui.main_window import MainWindow
    from droplet_vision.ui.cine_controller import CineController


@unittest.skipUnless(QT_AVAILABLE, 'Optional Qt unavailable')
class RefractionUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        settings = QSettings(str(self.folder / 'settings.ini'), QSettings.Format.IniFormat)
        pref = patch.object(i18n, 'preferences', return_value=settings)
        pref.start(); self.addCleanup(pref.stop)
        with patch.dict(os.environ, {'DROPLET_VISION_LANGUAGE': 'en_US'}):
            self.window = MainWindow(controller=CineController(reader_factory=EditorReader))
        self.addCleanup(self.close_window)
        self.window.show()
        self.window.open_cine('fake.cine')
        wait_for(lambda: self.window.current_record is not None)
        self.editor = self.window.editor
        self.panel = self.window.annotation_panel
        self.workflow = self.editor.workflow

    def close_window(self):
        with patch.object(QMessageBox, 'warning', return_value=QMessageBox.StandardButton.Discard):
            self.window.close()
        self.app.processEvents()
        i18n.set_language('en_US')

    def test_seven_buttons_i18n_polygon_edit_history_visibility_roundtrip(self):
        self.assertEqual(list(self.panel.object_buttons), ORDER)
        self.panel.object_buttons['parent_droplet'].click()
        self.assertTrue(self.editor.create_annotation('polygon', {'points': [[20,20],[130,20],[130,130],[20,130]]}))
        parent = self.editor.selected_record().to_dict()
        raw = self.window.raw_image.copy()
        self.panel.object_buttons[NEW].click()
        self.assertEqual(self.editor.tool_key, 'polygon')
        self.assertTrue(self.editor.actions['magic_wand'].isEnabled())
        self.assertFalse(self.editor.can_draw('point'))
        self.workflow.suggest_name()
        self.assertEqual(self.workflow.instance_name.text(), 'Refraction_01')
        for point in ([40,40],[100,40],[100,100],[40,100],[40,40]):
            self.editor.tool.mouse_press(point)
            self.editor.tool.mouse_release(point)
        self.assertTrue(self.editor.tool.draft.closed)
        draft = self.editor.tool.draft.snapshot()
        for language, text in [('zh_CN', '折射透光'), ('en_US', 'Refracted light region')]:
            self.window.change_language(language)
            self.assertEqual(self.panel.object_buttons[NEW].text(), text)
            self.assertEqual(self.editor.tool.draft.snapshot(), draft)
        self.assertTrue(self.editor.tool.commit())
        original = self.editor.selected_record()
        self.assertEqual(original.label_id, NEW)
        self.assertEqual(original.attributes['instance_name'], 'Refraction_01')
        self.editor.switch_tool('select')
        self.assertTrue(self.editor.insert_vertex([70,40]))
        self.assertEqual(len(self.editor.selected_record().geometry['points']), 5)
        self.assertTrue(self.editor.delete_vertex())
        current = self.editor.selected_record()
        moved = deepcopy(current.geometry); moved['points'][1] = [110,40]
        self.assertTrue(self.editor.edit_annotation(current.annotation_id, moved))
        edited = self.editor.selected_record()
        self.assertEqual(edited.derived_from, current.annotation_id)
        self.editor.undo()
        self.assertIn(current.annotation_id, self.editor.document.active_annotation_ids)
        self.editor.redo()
        self.editor.select(edited.annotation_id)
        self.assertEqual(self.editor.selected_record().geometry, moved)
        self.assertTrue(self.editor.rename_selected('Refraction_02'))
        renamed = self.editor.selected_record()
        self.assertEqual(self.window.canvas.overlays.by_id[renamed.annotation_id].data(1), '#39BFD4')
        before = self.editor.document.to_dict()
        self.panel.eye_buttons[renamed.annotation_id].click()
        self.assertNotIn(renamed.annotation_id, self.window.canvas.overlays.by_id)
        self.assertEqual(self.editor.document.to_dict(), before)
        self.panel.eye_buttons[renamed.annotation_id].click()
        self.assertIn(renamed.annotation_id, self.window.canvas.overlays.by_id)
        self.assertEqual(self.editor.document.records.get(parent['annotation_id']).to_dict(), parent)
        self.assertIsNone(self.editor.document.frame_state(0))
        self.assertEqual(self.editor.document.frame_state_records, ())
        self.assertEqual(set(renamed.geometry), {'points'})
        self.assertEqual(self.editor.document.records.get(original.annotation_id).to_dict(), original.to_dict())
        path = self.folder / 'refraction.json'
        records = [r.to_dict() for r in self.editor.document.active_records()]
        self.editor.save(path); self.assertTrue(self.editor.load(path))
        self.assertEqual([r.to_dict() for r in self.editor.document.active_records()], records)
        self.assertEqual(self.editor.document.scheme['version'], '1.1')
        np.testing.assert_array_equal(self.window.raw_image, raw)

    def test_magic_wand_confirm_undo_no_automatic_states(self):
        self.panel.object_buttons[NEW].click()
        self.editor.switch_tool('magic_wand')
        image = np.full((256,256), 200, dtype=np.uint8)
        image[30:90,40:110] = 20
        image.flags.writeable = False
        self.window.raw_image = image
        self.editor.tool.mouse_press([60,60])
        self.assertTrue(self.editor.tool.draft.closed)
        self.assertTrue(self.editor.tool.commit())
        records = self.editor.document.active_records()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].label_id, NEW)
        self.assertEqual(records[0].attributes['creation_tool'], 'magic_wand')
        self.assertEqual(records[0].geometry_type, 'polygon')
        self.editor.undo(); self.assertFalse(self.editor.document.active_records())
        self.editor.redo(); self.assertEqual(self.editor.document.active_records()[0].to_dict(), records[0].to_dict())
        self.assertIsNone(self.editor.document.frame_state(0))
        np.testing.assert_array_equal(image[30:90,40:110], 20)
        self.assertFalse(image.flags.writeable)

    def test_old_documents_keep_six_labels_until_explicit_upgrade(self):
        self.panel.object_buttons['internal_cavity_candidate'].click()
        self.editor.create_annotation('polygon', {'points': [[20,20],[100,20],[100,100]]})
        old = load_scheme(baseline_path('droplet_annotation_scheme_v1'))
        self.editor.document.scheme = old
        self.editor.document.taxonomy = {'labels': deepcopy(old['objects']['labels'])}
        path = self.folder / 'old.json'; self.editor.save(path)
        before = path.read_bytes()
        records = [r.to_dict() for r in self.editor.document.records.records()]
        self.assertTrue(self.editor.load(path))
        self.assertEqual(len(self.panel.object_buttons), 6)
        self.assertNotIn(NEW, self.panel.object_buttons)
        self.assertFalse(self.editor.document.dirty)
        # Choosing a new scheme alone must not migrate the document.
        self.workflow.scheme_selector.setCurrentIndex(0)
        self.assertEqual(self.editor.document.scheme['version'], '1.0')
        self.workflow.apply_button.click()
        self.assertEqual(self.editor.document.scheme['version'], '1.1')
        self.assertIn(NEW, self.panel.object_buttons)
        self.assertEqual([r.to_dict() for r in self.editor.document.records.records()], records)
        self.assertEqual(path.read_bytes(), before)
        # Pre-Scheme JSON also remains unversioned and clean, with six old labels.
        unversioned = json.loads(before); unversioned.pop('scheme')
        legacy = self.folder / 'unversioned.json'
        legacy.write_text(json.dumps(unversioned), encoding='utf-8')
        with patch.object(QMessageBox, 'warning', return_value=QMessageBox.StandardButton.Discard):
            self.editor.load(legacy)
        self.assertEqual(self.editor.document.scheme, {})
        self.assertFalse(self.editor.document.dirty)
        self.assertEqual(len(self.panel.object_buttons), 6)
        self.window.open_cine('other.cine')
        wait_for(lambda: self.window.current_record is not None and self.editor.document is not None)
        self.assertEqual(self.editor.document.scheme['version'], '1.1')
        self.assertEqual(list(self.panel.object_buttons), ORDER)

    def test_package_offline_quick_save_reopen_and_legacy_snapshot(self):
        from test_uniform_annotation_package import empty_package
        from droplet_vision.review_package import AnnotationPackage, export_package
        from droplet_vision.schema import FrameResult
        local, pixels, package = empty_package()
        path = self.folder / 'raw.dvapkg'; package.save(path)
        manager = self.window.review_manager
        with patch.object(manager.normal_controller, '_reader_factory', side_effect=AssertionError('Cine accessed')):
            self.assertTrue(manager.open(AnnotationPackage.open(path)))
            self.assertEqual(list(self.panel.object_buttons), ORDER)
            self.panel.object_buttons[NEW].click()
            self.assertTrue(self.editor.create_annotation('polygon', {'points': [[2,2],[12,2],[12,12]]}))
            record = self.editor.selected_record().to_dict()
            self.assertTrue(manager.quick_save())
            self.assertTrue(manager.open(AnnotationPackage.open(path)))
            self.assertEqual(self.editor.document.active_records()[0].to_dict(), record)
            self.assertFalse(self.editor.document.frame_state_records)
            np.testing.assert_array_equal(self.window.raw_image, pixels)
        # Legacy package carries its own v1.0 snapshot, even in a v1.1 application.
        from test_review_package import fixture
        local, _, _, pixels, _ = fixture()
        old = load_scheme(baseline_path('droplet_annotation_scheme_v1'))
        local.scheme = old
        package = export_package([{'document': local, 'targets': [10],
            'get_frame': lambda i: pixels, 'get_metadata': lambda i: FrameResult(local.cine_id, i)}], old, 0)
        package.manifest['package_format_version'] = 1
        package.manifest.pop('package_kind'); package.manifest.pop('package_purpose')
        legacy = self.folder / 'old.dvrpkg'; package.save(legacy)
        self.assertTrue(manager.open(AnnotationPackage.open(legacy)))
        self.assertNotIn(NEW, self.panel.object_buttons)
        self.assertEqual(len(self.panel.object_buttons), 6)
        self.workflow.scheme_selector.setCurrentIndex(0)
        self.workflow.apply_scheme()  # A disabled UI action also guards programmatic calls.
        self.assertEqual(self.editor.document.scheme['version'], '1.0')
        self.window.open_cine('other.cine')
        wait_for(lambda: self.window.current_record is not None and self.window.current_record.cine_id == 'fake')
        self.assertEqual(self.editor.document.scheme['version'], '1.1')
        versions = {self.workflow.scheme_selector.itemData(i)['version']
                    for i in range(self.workflow.scheme_selector.count())}
        self.assertTrue({'1.0', '1.1'} <= versions)
