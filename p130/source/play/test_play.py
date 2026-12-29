import unittest
import xml.etree.ElementTree as ET
from verify_bundle import ANDROID, check_apk_manifest, check_manifest


class PlayManifest(unittest.TestCase):
    def setUp(self):
        self.root = ET.Element("manifest", package="fr.terminagotchi.essai.p130")
        self.sdk = ET.SubElement(self.root, "uses-sdk", {
            ANDROID + "targetSdkVersion": "36", ANDROID + "minSdkVersion": "26"})
        self.app = ET.SubElement(self.root, "application", {ANDROID + "allowBackup": "false"})

    def test_play(self):
        check_manifest(self.root)

    def test_debogage_interdit(self):
        self.app.set(ANDROID + "debuggable", "true")
        with self.assertRaises(ValueError):
            check_manifest(self.root)

    def test_sauvegarde_automatique(self):
        self.app.set(ANDROID + "allowBackup", "true")
        with self.assertRaises(ValueError):
            check_manifest(self.root)
        del self.app.attrib[ANDROID + "allowBackup"]
        with self.assertRaises(ValueError):
            check_manifest(self.root)

    def test_cible_ancienne(self):
        self.sdk.set(ANDROID + "targetSdkVersion", "34")
        with self.assertRaises(ValueError):
            check_manifest(self.root)

    def test_paquet_different(self):
        self.root.set("package", "fr.inconnu")
        with self.assertRaises(ValueError):
            check_manifest(self.root)

    def test_permission_laterale(self):
        ET.SubElement(self.root, "uses-permission", {ANDROID + "name": "android.permission.REQUEST_INSTALL_PACKAGES"})
        with self.assertRaises(ValueError):
            check_manifest(self.root)

    def test_reseau_et_superposition(self):
        for name in ("VIBRATE", "POST_NOTIFICATIONS", "INTERNET", "SYSTEM_ALERT_WINDOW", "FOREGROUND_SERVICE", "FOREGROUND_SERVICE_SPECIAL_USE"):
            with self.subTest(name=name):
                node = ET.SubElement(self.root, "uses-permission", {ANDROID + "name": "android.permission." + name})
                with self.assertRaises(ValueError):
                    check_manifest(self.root)
                self.root.remove(node)

    def test_visibilite(self):
        ET.SubElement(self.root, "queries")
        with self.assertRaises(ValueError):
            check_manifest(self.root)

    def test_recepteurs_notifications(self):
        for name in (".NotifVie", ".Rappels"):
            with self.subTest(name=name):
                node = ET.SubElement(self.app, "receiver", {ANDROID + "name": name})
                with self.assertRaises(ValueError):
                    check_manifest(self.root)
                self.app.remove(node)

    def test_service_bulle(self):
        ET.SubElement(self.app, "service", {ANDROID + "name": ".BulleService"})
        with self.assertRaises(ValueError):
            check_manifest(self.root)

    def test_fournisseur_lateral(self):
        ET.SubElement(self.app, "provider", {ANDROID + "name": "fr.terminagotchi.MajFournisseur"})
        with self.assertRaises(ValueError):
            check_manifest(self.root)


class ApkEssai(unittest.TestCase):
    info = """package: name='fr.terminagotchi.essai.p130' versionCode='91'
minSdkVersion:'26'
targetSdkVersion:'36'
application-label:'Termina Essai P130'
launchable-activity: name='fr.terminagotchi.TerminalActivity'
"""
    tree = "E: application\n  A: android:allowBackup(0x01010280)=false\n"

    def test_identite_distincte(self):
        check_apk_manifest(self.info, self.tree)

    def test_refus(self):
        for key, value in ((".essai", ""), ("Termina Essai P130", "Termina"),
                           ("36", "34"), ("TerminalActivity", "Other")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_apk_manifest(self.info.replace(key, value), self.tree)
        for line in ("E: queries", "E: uses-permission", "A: android:debuggable=true", "E: service"):
            with self.subTest(line=line), self.assertRaises(ValueError):
                check_apk_manifest(self.info, self.tree + line)
        with self.assertRaises(ValueError):
            check_apk_manifest(self.info, self.tree.replace("false", "true"))


if __name__ == "__main__":
    unittest.main()
