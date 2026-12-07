"""Confirm, upgrade in place in the UI, Save As, reopen and continue work."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QMessageBox
from droplet_vision.ui import i18n
from droplet_vision.ui.main_window import MainWindow
from droplet_vision.review_package import AnnotationPackage
from test_package_scheme_upgrade import legacy_work


class PackageSchemeUpgradeUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        settings = QSettings(str(self.folder/'settings.ini'),QSettings.Format.IniFormat)
        pref = patch.object(i18n,'preferences',return_value=settings)
        pref.start();self.addCleanup(pref.stop)
        self.window = MainWindow();self.addCleanup(self.close)
        self.window.show()
        self.local, _, package = legacy_work()
        self.source = self.folder/'partial.dvapkg';package.save(self.source)
        self.original = self.source.read_bytes()
        self.manager = self.window.review_manager
        self.manager.open(AnnotationPackage.open(self.source),'Collaborator')
        self.workflow = self.window.editor.workflow

    def close(self):
        with patch.object(QMessageBox,'warning',return_value=QMessageBox.StandardButton.Discard):
            self.window.close()
        self.app.processEvents()
        i18n.set_language('en_US')

    def upgrade(self, path=''):
        with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes), \
                patch('droplet_vision.ui.review_package.QFileDialog.getSaveFileName',return_value=(str(path),'')):
            return self.manager.upgrade_scheme()

    def test_detect_preview_cancel_and_live_translation(self):
        self.assertTrue(self.workflow.upgrade_button.isEnabled())
        self.assertFalse(self.workflow.apply_button.isEnabled())
        self.assertFalse(self.workflow.modify_button.isEnabled())
        self.assertFalse(self.workflow.load_button.isEnabled())
        self.assertFalse(self.workflow.scheme_selector.isEnabled())
        before = self.manager.package.files()
        for lang,title in [('en_US','Upgrade annotation scheme...'),('zh_CN','升级标注方案…')]:
            self.window.change_language(lang)
            self.assertEqual(self.workflow.upgrade_button.text(),title)
            self.assertIn('1.0',self.workflow.upgrade_info.text())
            self.assertIn('1.1',self.workflow.upgrade_info.text())
            with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Cancel) as confirm:
                self.assertFalse(self.manager.upgrade_scheme())
            self.assertIn('refracted_light_region',confirm.call_args.args[2])
            self.assertEqual(self.manager.package.files(),before)
        self.assertEqual(len(self.window.annotation_panel.object_buttons),6)
        self.assertFalse(self.manager.package.dirty)
        self.assertEqual(self.source.read_bytes(),self.original)

    def test_upgrade_save_continue_quick_save_and_reopen(self):
        self.window.navigate(14)
        editor = self.window.editor
        selected = next(r for r in editor.document.active_records(14) if r.label_id=='internal_cavity_candidate')
        editor.select(selected.annotation_id)
        raw = self.window.raw_image.copy(); frame = self.window.current_record
        before = [r.to_dict() for r in editor.document.records.records()]
        states = [r.to_dict() for r in editor.document.frame_state_records]
        progress = self.manager.package.progress(self.local.cine_id)
        saved = self.folder/'upgraded.dvapkg'
        self.assertTrue(self.upgrade(saved))
        self.assertEqual(self.manager.package.path,saved)
        self.assertFalse(self.manager.package.dirty)
        self.assertIs(self.window.current_record,frame)
        self.assertEqual(editor.selected_id,selected.annotation_id)
        self.assertEqual([r.to_dict() for r in editor.document.records.records()],before)
        self.assertEqual([r.to_dict() for r in editor.document.frame_state_records],states)
        self.assertEqual(self.manager.package.progress(self.local.cine_id),progress)
        self.assertEqual(len(self.window.annotation_panel.object_buttons),7)
        self.assertFalse(self.workflow.upgrade_button.isEnabled())
        np.testing.assert_array_equal(self.window.raw_image,raw)
        self.window.annotation_panel.object_buttons['refracted_light_region'].click()
        self.workflow.suggest_name()
        self.assertTrue(editor.create_annotation('polygon',{'points':[[12,12],[18,12],[18,18]]}))
        new = editor.selected_record()
        self.assertTrue(self.window.transport.save_package.isVisible())
        self.assertTrue(self.manager.quick_save())
        self.assertTrue(self.manager.open(AnnotationPackage.open(saved)))
        self.window.navigate(14)
        self.assertEqual(editor.document.records.get(new.annotation_id).to_dict(),new.to_dict())
        self.assertEqual(len(self.window.annotation_panel.object_buttons),7)
        self.assertEqual(self.source.read_bytes(),self.original)
        self.assertEqual(len(AnnotationPackage.open(self.source).scheme['objects']['labels']),6)

    def test_cancel_save_as_retains_dirty_upgrade_and_blocks_original_overwrite(self):
        self.assertTrue(self.upgrade())
        self.assertTrue(self.manager.package.dirty)
        self.assertTrue(self.manager.package.upgrade_needs_save_as)
        self.assertTrue(self.window.transport.save_package.isVisible())
        with patch('droplet_vision.ui.review_package.QFileDialog.getSaveFileName',return_value=(str(self.source),'')), \
                patch.object(self.window,'_error') as error:
            self.assertFalse(self.manager.quick_save())
        self.assertTrue(error.called)
        self.assertTrue(self.manager.package.dirty)
        self.assertEqual(self.source.read_bytes(),self.original)
        with patch('droplet_vision.ui.review_package.QFileDialog.getSaveFileName',return_value=(str(self.folder/'copy.dvapkg'),'')):
            self.assertTrue(self.manager.quick_save())
        self.assertFalse(self.manager.package.dirty)

    def test_return_import_gives_source_upgrade_instructions_without_mutation(self):
        saved = self.folder/'returned.dvapkg';self.upgrade(saved)
        self.manager.leave()
        self.window.editor.document = self.local
        before = self.local.to_dict()
        self.window.change_language('zh_CN')
        with patch('droplet_vision.ui.review_package.QFileDialog.getOpenFileName',return_value=(str(saved),'')), \
                patch.object(self.window,'_error') as error:
            self.manager.import_dialog()
        self.assertIn('请先升级源标注文档',error.call_args.args[0])
        self.assertIs(self.window.editor.document,self.local)
        self.assertEqual(self.local.to_dict(),before)
