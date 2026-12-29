"""Vérifie le manifeste Play et la présence des ressources dans le véritable bundle."""
import hashlib
import re
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ANDROID = "{http://schemas.android.com/apk/res/android}"


def check_manifest(root):
    sdk = root.find("uses-sdk")
    if (root.get("package") != "fr.terminagotchi.essai.p130" or sdk is None or
            sdk.get(ANDROID + "targetSdkVersion") != "36" or
            sdk.get(ANDROID + "minSdkVersion") != "26"):
        raise ValueError("Identité ou SDK inattendu")
    app = root.find("application")
    if app is None or app.get(ANDROID + "allowBackup") != "false":
        raise ValueError("Sauvegarde automatique non désactivée")
    if app.get(ANDROID + "debuggable", "false") != "false":
        raise ValueError("Débogage interdit")
    if root.find("queries") is not None:
        raise ValueError("Visibilité des applications demandée")
    for node in root.iter():
        name = node.get(ANDROID + "name", "")
        if node.tag.startswith("uses-permission") or name.endswith((".BulleService", ".NotifVie", ".Rappels")):
            raise ValueError(f"Capacité interdite dans Play éducatif: {name}")
        if (name.endswith(".MajFournisseur") or
                node.get(ANDROID + "authorities") == "fr.terminagotchi.maj"):
            raise ValueError("Mise à jour latérale présente")


def check_bundle(bundle, tool):
    digest = hashlib.sha256(tool.read_bytes()).hexdigest()
    if digest != "378b5434cd1378bef6b2bc527b8c7f0ff2584b273830335bce54d6d0813c8584":
        raise ValueError("Utiliser bundletool-all-1.18.2.jar officiel")
    command = ["java", "-jar", str(tool)]
    subprocess.run(command + ["validate", "--bundle", str(bundle)], check=True)
    manifest = subprocess.check_output(command + ["dump", "manifest", "--bundle", str(bundle)])
    check_manifest(ET.fromstring(manifest))
    check_contents(bundle, "base/assets/", "base/dex/")


def check_contents(bundle, asset_prefix, dex_prefix):
    assets = Path(__file__).resolve().parents[1] / "app/src/main/assets"
    # AGP encode certains noms APK en UTF-8 sans lever le drapeau ZIP correspondant.
    with ZipFile(bundle, metadata_encoding="utf-8") as z:
        files = [p for p in assets.rglob("*") if p.is_file()]
        expected = {asset_prefix + p.relative_to(assets).as_posix() for p in files}
        actual = [n for n in z.namelist() if n.startswith(asset_prefix) and not n.endswith("/")]
        if len(expected) != 4262 or len(actual) != 4262 or set(actual) != expected:
            raise ValueError("Inventaire des assets différent des 4262 fichiers attendus")
        for p in files:
            if z.read(asset_prefix + p.relative_to(assets).as_posix()) != p.read_bytes():
                raise ValueError(f"Ressource différente: {p}")
        dex = [n for n in z.namelist() if re.fullmatch(dex_prefix + r"classes[0-9]*[.]dex", n)]
        if not dex or not any(b"Lfr/terminagotchi/TerminalActivity;" in z.read(n) for n in dex):
            raise ValueError("Entrée du terminal absente du DEX")
        if any(
                marker in data for n in dex for data in [z.read(n)]
                for marker in (b"Lfr/terminagotchi/MajFournisseur;", b"Lfr/terminagotchi/BulleService;")):
            raise ValueError("DEX absent ou service interdit embarqué")
    print(f"Manifeste et {len(files)} fichiers de ressources vérifiés.")


def check_apk_manifest(info, tree):
    if not (re.search(r"^package: name='fr[.]terminagotchi[.]essai[.]p130'", info, re.M)
            and re.search(r"^application-label:'Termina Essai P130'$", info, re.M)
            and re.search(r"^launchable-activity: name='fr[.]terminagotchi[.]TerminalActivity'", info, re.M)
            and re.search(r"^(?:minSdkVersion|sdkVersion):'26'$", info, re.M)
            and re.search(r"^targetSdkVersion:'36'$", info, re.M)):
        raise ValueError("Identité, SDK ou libellé de l'APK incorrect")
    if ("application-debuggable" in info or "uses-permission" in info
            or re.search(r"E: (uses-permission|queries|service|provider)|[.](NotifVie|Rappels)\b", tree)
            or not re.search(r"android:allowBackup[^=]*=(?:\(type 0x12\))?(?:0x0|false)\s*$", tree, re.M)
            or re.search(r"android:debuggable[^=]*=(?!\(type 0x12\)0x0\s*$|false\s*$)", tree, re.M)):
        raise ValueError("Capacité interdite ou sauvegarde active dans l'APK")


def check_apk(apk, tools):
    subprocess.run([tools / "apksigner", "verify", "--verbose", apk], check=True)
    subprocess.run([tools / "zipalign", "-c", "4", apk], check=True)
    cmd = [tools / "aapt2", "dump"]
    info = subprocess.check_output(cmd + ["badging", apk], text=True)
    tree = subprocess.check_output(cmd + ["xmltree", apk, "--file", "AndroidManifest.xml"], text=True)
    check_apk_manifest(info, tree)
    check_contents(apk, "assets/", "")


if __name__ == "__main__":
    check_bundle(Path(sys.argv[1]), Path(sys.argv[2]))
