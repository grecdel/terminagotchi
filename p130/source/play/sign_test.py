"""Construit et signe exclusivement une copie d'essai avec une clé jetable."""
import hashlib
import os
from pathlib import Path
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory

from verify_bundle import check_apk, check_bundle

project = Path(__file__).resolve().parent
tool = Path(sys.argv[1]).resolve()
output = project / "build/validation/Termina-test.aab"
tools = Path(os.environ["ANDROID_HOME"]) / "build-tools/35.0.0"
apk_output = output.with_name("Termina-Essai.apk")
if output.exists() or apk_output.exists(): raise RuntimeError("Candidat déjà scellé")
subprocess.run(["gradle", "--offline", "-p", str(project), "bundleEssai", "assembleEssai"], check=True)
apks = list((project / "build/outputs/apk/essai").glob("*.apk"))
if len(apks) != 1:
    raise RuntimeError("Un seul APK essai attendu")
bundles = list((project / "build/outputs/bundle/essai").glob("*.aab"))
if len(bundles) != 1:
    raise RuntimeError("Un seul bundle attendu")
with TemporaryDirectory(dir=project / "build") as tmp:
    # Aucun mot de passe de production, aucune clé importée ni conservée.
    env = dict(os.environ, TEST_PASS=secrets.token_urlsafe(32))
    ks = str(Path(tmp) / "test.p12")
    signed = Path(tmp) / "signed.aab"
    subprocess.run(["keytool", "-genkeypair", "-alias", "essai", "-keyalg", "RSA",
                    "-keysize", "3072", "-validity", "30", "-dname", "CN=Termina P130 Test",
                    "-storetype", "PKCS12", "-keystore", ks, "-storepass:env", "TEST_PASS"],
                   check=True, env=env)
    subprocess.run(["jarsigner", "-keystore", ks, "-storepass:env", "TEST_PASS",
                    "-signedjar", str(signed), str(bundles[0]), "essai"], check=True, env=env)
    subprocess.run(["jarsigner", "-verify", "-strict", "-keystore", ks,
                    "-storepass:env", "TEST_PASS", str(signed), "essai"], check=True, env=env)
    check_bundle(signed, tool)
    apk = Path(tmp) / "essai.apk"
    subprocess.run([tools / "apksigner", "sign", "--ks", ks, "--ks-key-alias", "essai",
                    "--ks-pass", "env:TEST_PASS", "--v4-signing-enabled", "false",
                    "--out", apk, apks[0]], env=env, check=True)
    check_apk(apk, tools)
    output.parent.mkdir(exist_ok=True)
    signed.replace(output)
    apk.replace(apk_output)
for path in (output, apk_output):
    print(hashlib.sha256(path.read_bytes()).hexdigest(), path)
