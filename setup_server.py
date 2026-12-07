#!/usr/bin/env python3
"""Script d'installation et de déploiement automatisé pour TMS EXPRESS 5.0.

Automatise :
1. Vérification des prérequis (Python, Node, npm, PostgreSQL)
2. Détection de l'adresse IP du serveur / configuration du nom de domaine
3. Configuration de backend/.env et initialisation de la base PostgreSQL
4. Création du virtualenv Python et installation des packages requis
5. Configuration de frontend/.env.local et compilation de production (npm run build)
6. Création des répertoires de logs et configuration de PM2
7. Ouverture des ports pare-feu (Firewall)
"""

import argparse
import os
import sys
import subprocess
import socket
import secrets
import platform
import shutil
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"
LOGS_DIR = ROOT_DIR / "logs"

IS_WINDOWS = platform.system().lower() == "windows"


def print_banner():
    print("""
=======================================================================
   🚀  TMS EXPRESS 5.0 — INSTALLATEUR AUTOMATISÉ POUR SERVEUR
=======================================================================
   Ce script configure l'ensemble des services pour transformer cette
   machine en serveur opérationnel (Backend FastAPI + Frontend Next.js
   + Base de Données PostgreSQL + Démarrage en arrière-plan PM2).
=======================================================================
""")


def get_local_ip():
    """Détecte l'adresse IP locale de la machine sur le réseau (LAN / Wi-Fi)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"


def run_cmd(cmd, cwd=None, exit_on_fail=True, shell=True):
    """Exécute une commande shell avec affichage direct."""
    print(f"   ➔ Exécution : {cmd if isinstance(cmd, str) else ' '.join(cmd)}")
    res = subprocess.run(cmd, cwd=cwd, shell=shell)
    if res.returncode != 0 and exit_on_fail:
        print(f"\n❌ ERREUR : La commande a échoué avec le code {res.returncode}.")
        sys.exit(res.returncode)
    return res.returncode == 0


def step_1_check_prerequisites():
    print("\n[Étape 1/6] 🔍 Vérification des prérequis système...")

    # Ajout du chemin Node.js sous Windows si présent mais non encore dans le PATH
    if IS_WINDOWS:
        common_node = Path(r"C:\Program Files\nodejs")
        if common_node.exists() and str(common_node) not in os.environ.get("PATH", ""):
            os.environ["PATH"] = f"{common_node};{os.environ.get('PATH', '')}"

    # Node.js
    node_ok = shutil.which("node") is not None
    npm_ok = shutil.which("npm") is not None
    print(f"   • Node.js : {'✓ Présent' if node_ok else '❌ Manquant (Veuillez installer Node.js v18+)'}")
    print(f"   • npm     : {'✓ Présent' if npm_ok else '❌ Manquant'}")

    if not (node_ok and npm_ok):
        print("\n❌ Node.js et npm sont obligatoires pour faire tourner le Frontend.")
        print("   Téléchargez et installez Node.js depuis : https://nodejs.org/")
        sys.exit(1)

    # Python
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    print(f"   • Python  : ✓ Présent (Version {py_ver})")
    if sys.version_info < (3, 10):
        print("❌ Python 3.10+ est requis.")
        sys.exit(1)

    # Dossier logs
    LOGS_DIR.mkdir(exist_ok=True)
    print("   • Dossier logs/ : ✓ Prêt")


def step_2_configure_network_and_env(args):
    print("\n[Étape 2/6] 🌐 Configuration Réseau & Adresses d'accès...")
    detected_ip = get_local_ip()
    print(f"   • Adresse IP locale détectée sur cette machine : {detected_ip}")

    if args.host:
        server_host = args.host.strip()
    elif args.auto:
        server_host = detected_ip
        print(f"   • Mode automatique activé : Utilisation de l'IP {server_host}")
    else:
        try:
            server_host = input(
                f"   Entrez l'adresse IP ou le nom de domaine de ce serveur [{detected_ip}] : "
            ).strip()
        except (EOFError, KeyboardInterrupt):
            server_host = detected_ip
        if not server_host:
            server_host = detected_ip

    print(f"   ✓ Les clients se connecteront à l'API sur : http://{server_host}:8000/api/v1")
    print(f"   ✓ L'interface Web sera accessible sur     : http://{server_host}:3000")

    # Configuration DB
    existing_db_url = None
    backend_env_path = BACKEND_DIR / ".env"
    if backend_env_path.exists():
        try:
            with open(backend_env_path, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip().startswith("DATABASE_URL="):
                        val = line.strip().split("=", 1)[1].strip().strip('"').strip("'")
                        if val:
                            existing_db_url = val
        except Exception:
            pass

    if existing_db_url and not existing_db_url.startswith(("postgresql", "sqlite")):
        existing_db_url = None

    default_db_url = existing_db_url or "postgresql+psycopg://postgres:root@localhost:5432/tms_express_db"
    if args.db_url:
        raw_db_url = args.db_url.strip()
        if "://" not in raw_db_url:
            database_url = f"postgresql+psycopg://postgres:{raw_db_url}@localhost:5432/tms_express_db"
        else:
            database_url = raw_db_url
    elif args.auto:
        database_url = default_db_url
        print("   • Mode automatique : utilisation de la configuration de base existante.")
    else:
        print("\n   Configuration de la base de données PostgreSQL :")
        try:
            db_input = input(
                f"   DATABASE_URL [{default_db_url}] : "
            ).strip()
        except (EOFError, KeyboardInterrupt):
            db_input = default_db_url
        if db_input:
            if "://" not in db_input:
                database_url = f"postgresql+psycopg://postgres:{db_input}@localhost:5432/tms_express_db"
            else:
                database_url = db_input
        else:
            database_url = default_db_url

    # Écriture backend/.env
    backend_env_path = BACKEND_DIR / ".env"
    secret_key = secrets.token_urlsafe(32)
    backend_env_content = f"""# Configuration Production Générée Automatiquement
DATABASE_URL={database_url}
SECRET_KEY={secret_key}
ENVIRONMENT=production
PROJECT_NAME="TMS EXPRESS"
COMPANY_NAME="RASOLONJATOVO TSIORY MANANTSOA TEDD (ARIA BOX)"
COMPANY_NIF="6005585688"
COMPANY_STAT="47110112021004864"
COMPANY_RCS="RCS Antananarivo 2026"
COMPANY_CIF="0141713 / DGI - N"
COMPANY_ADDRESS="Lot II T 70 B Ampandrana Atsinanana, Antananarivo 101"
COMPANY_PHONE="+261 34 00 000 00"
COMPANY_EMAIL="contact@ariabox.mg"
"""
    with open(backend_env_path, "w", encoding="utf-8") as f:
        f.write(backend_env_content)
    print(f"   ✓ Fichier {backend_env_path} créé avec succès.")

    # Écriture frontend/.env.local
    frontend_env_path = FRONTEND_DIR / ".env.local"
    frontend_env_content = f"""# Configuration Production Générée Automatiquement
NEXT_PUBLIC_API_URL="http://{server_host}:8000/api/v1"

# Identifiants de l'Entreprise et de l'Application
NEXT_PUBLIC_APP_NAME="TMS EXPRESS"
NEXT_PUBLIC_COMPANY_NAME="RASOLONJATOVO TSIORY MANANTSOA TEDD (ARIA BOX)"
NEXT_PUBLIC_COMPANY_NIF="6005585688"
NEXT_PUBLIC_COMPANY_STAT="47110112021004864"
NEXT_PUBLIC_COMPANY_RCS="RCS Antananarivo 2026"
NEXT_PUBLIC_COMPANY_CIF="0141713 / DGI - N"
NEXT_PUBLIC_COMPANY_ADDRESS="Lot II T 70 B Ampandrana Atsinanana, Antananarivo 101"
NEXT_PUBLIC_COMPANY_PHONE="+261 34 00 000 00"
NEXT_PUBLIC_COMPANY_EMAIL="contact@ariabox.mg"
NEXT_PUBLIC_CURRENCY="MGA"
"""
    with open(frontend_env_path, "w", encoding="utf-8") as f:
        f.write(frontend_env_content)
    print(f"   ✓ Fichier {frontend_env_path} créé avec succès.")

    return server_host, database_url


def step_3_setup_backend_venv():
    print("\n[Étape 3/6] 🐍 Installation de l'environnement Python & Dépendances Backend...")

    venv_dir = BACKEND_DIR / ".venv"
    pip_exe = venv_dir / ("Scripts/pip.exe" if IS_WINDOWS else "bin/pip")
    py_exe = venv_dir / ("Scripts/python.exe" if IS_WINDOWS else "bin/python")

    # Vérification si le venv existant est sain et exécutable sur cette machine
    is_venv_healthy = False
    if venv_dir.exists() and py_exe.exists():
        try:
            check = subprocess.run(
                [str(py_exe), "-c", "import sys; sys.exit(0)"],
                capture_output=True,
                timeout=5,
            )
            is_venv_healthy = (check.returncode == 0)
        except Exception:
            is_venv_healthy = False

    if not is_venv_healthy:
        if venv_dir.exists():
            print("   • L'environnement virtuel existant provient d'une autre machine ou est invalide.")
            print("   • Recréation propre du virtualenv pour cette machine...")
            shutil.rmtree(venv_dir, ignore_errors=True)
        else:
            print("   • Création du virtualenv...")
        run_cmd(f'"{sys.executable}" -m venv "{venv_dir}"')
    else:
        print("   • Virtualenv déjà présent et opérationnel sur cette machine.")

    print("   • Mise à jour de pip et installation des packages...")
    run_cmd(f'"{py_exe}" -m pip install --upgrade pip', exit_on_fail=False)
    req_file = BACKEND_DIR / "requirements.txt"
    run_cmd(f'"{py_exe}" -m pip install -r "{req_file}"')
    print("   ✓ Dépendances Python installées.")

    return py_exe


def step_4_init_database(py_exe, args, database_url=None):
    if args.skip_db:
        print("\n[Étape 4/6] ⏭️ Saut de l'initialisation de la base (--skip-db demandé).")
        return True
    print("\n[Étape 4/6] 🗄️ Initialisation et amorçage de la base de données PostgreSQL...")
    clean_script = "backend.app.infrastructure.database.clean_for_production"
    
    # Tester en priorité l'URL fournie, puis root et postgres
    candidate_urls = []
    if database_url:
        candidate_urls.append(database_url)
    for auto_url in [
        "postgresql+psycopg://postgres:root@localhost:5432/tms_express_db",
        "postgresql+psycopg://postgres:postgres@localhost:5432/tms_express_db",
        "postgresql+psycopg://postgres:admin@localhost:5432/tms_express_db",
    ]:
        if auto_url not in candidate_urls:
            candidate_urls.append(auto_url)

    connected = False

    def show_database_error(result):
        """Expose the useful PostgreSQL error while avoiding noisy full logs."""
        details = (result.stderr or result.stdout or "").strip()
        if details:
            print("      Détail :")
            print("      " + details[-1600:].replace("\n", "\n      "))

    for attempt, candidate in enumerate(candidate_urls, start=1):
        print(
            f"   • Tentative PostgreSQL {attempt}/{len(candidate_urls)} "
            "(initialisation limitée à 120 secondes)...",
            flush=True,
        )
        env_copy = os.environ.copy()
        env_copy["PYTHONPATH"] = str(ROOT_DIR)
        env_copy["DATABASE_URL"] = candidate
        env_copy["RECREATE_DB"] = "1" if getattr(args, "recreate_db", True) else "0"

        try:
            res = subprocess.run(
                [str(py_exe), "-m", clean_script],
                cwd=str(ROOT_DIR),
                env=env_copy,
                capture_output=True,
                text=True,
                timeout=120,
            )
        except subprocess.TimeoutExpired:
            print("   ⚠️ Délai dépassé après 120 secondes. Vérifiez que le service PostgreSQL est bien démarré.")
            return False

        if res.returncode == 0:
            print("   ✓ Base de données initialisée avec succès.")
            backend_env_path = BACKEND_DIR / ".env"
            if backend_env_path.exists():
                with open(backend_env_path, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                with open(backend_env_path, "w", encoding="utf-8") as f:
                    for l in lines:
                        if l.startswith("DATABASE_URL="):
                            f.write(f"DATABASE_URL={candidate}\n")
                        else:
                            f.write(l)
            connected = True
            break
        print("   ⚠️ Connexion ou initialisation échouée pour cette configuration.")
        show_database_error(res)

    if not connected:
        print("\n   ⚠️ Échec de connexion avec les mots de passe par défaut (root, postgres, admin).")
        manual_connected = False
        try:
            pwd_input = input("   Entrez le mot de passe de l'utilisateur 'postgres' : ").strip()
            if pwd_input:
                manual_url = f"postgresql+psycopg://postgres:{pwd_input}@localhost:5432/tms_express_db"
                env_copy = os.environ.copy()
                env_copy["PYTHONPATH"] = str(ROOT_DIR)
                env_copy["DATABASE_URL"] = manual_url
                env_copy["RECREATE_DB"] = "1" if getattr(args, "recreate_db", True) else "0"
                print("   • Dernière tentative avec le mot de passe fourni (120 secondes maximum)...", flush=True)
                try:
                    res = subprocess.run(
                        [str(py_exe), "-m", clean_script],
                        cwd=str(ROOT_DIR),
                        env=env_copy,
                        capture_output=True,
                        text=True,
                        timeout=120,
                    )
                except subprocess.TimeoutExpired:
                    print("   ⚠️ Délai dépassé : vérifiez que PostgreSQL est démarré et accessible sur le port 5432.")
                    return False
                if res.returncode == 0:
                    print("   ✓ Base de données initialisée avec succès.")
                    backend_env_path = BACKEND_DIR / ".env"
                    if backend_env_path.exists():
                        with open(backend_env_path, "r", encoding="utf-8") as f:
                            lines = f.readlines()
                        with open(backend_env_path, "w", encoding="utf-8") as f:
                            for l in lines:
                                if l.startswith("DATABASE_URL="):
                                    f.write(f"DATABASE_URL={manual_url}\n")
                                else:
                                    f.write(l)
                    manual_connected = True
                else:
                    print("   ⚠️ La connexion ou l'initialisation a échoué avec ce mot de passe.")
                    show_database_error(res)
        except (EOFError, KeyboardInterrupt):
            pass
        return manual_connected

    return True


def step_5_build_frontend(args):
    if args.skip_build:
        print("\n[Étape 5/6] ⏭️ Saut du build frontend (--skip-build demandé).")
        return
    print("\n[Étape 5/6] ⚛️ Installation et Compilation de Production du Frontend (Next.js)...")
    print("   • Installation des packages npm (npm install)...")
    run_cmd("npm install", cwd=str(FRONTEND_DIR))

    print("   • Compilation de production optimisée (npm run build)...")
    run_cmd("npm run build", cwd=str(FRONTEND_DIR))
    print("   ✓ Build de production Next.js généré avec succès.")


def step_6_setup_pm2(server_host):
    print("\n[Étape 6/6] ⚙️ Configuration du gestionnaire de démarrage en arrière-plan (PM2)...")

    # Mettre à jour ecosystem.config.js avec des chemins propres
    ecosystem_path = ROOT_DIR / "ecosystem.config.js"
    ecosystem_content = """const path = require("path");
const isWin = process.platform === "win32";

const pythonExec = isWin
  ? path.join(__dirname, "backend", ".venv", "Scripts", "python.exe")
  : path.join(__dirname, "backend", ".venv", "bin", "python");

module.exports = {
  apps: [
    {
      name: "tms-backend",
      script: pythonExec,
      args: "-m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000",
      cwd: __dirname,
      autorestart: true,
      max_restarts: 10,
      env: {
        PYTHONPATH: ".",
      },
      error_file: "./logs/backend_err.log",
      out_file: "./logs/backend.log",
    },
    {
      name: "tms-frontend",
      script: "npm",
      args: "start -- -p 3000",
      cwd: path.join(__dirname, "frontend"),
      autorestart: true,
      max_restarts: 10,
      error_file: "./logs/frontend_err.log",
      out_file: "./logs/frontend.log",
    },
  ],
};
"""
    with open(ecosystem_path, "w", encoding="utf-8") as f:
        f.write(ecosystem_content)
    print("   ✓ Fichier ecosystem.config.js mis à jour pour la production.")

    # Vérifier si PM2 est installé
    pm2_ok = shutil.which("pm2") is not None
    if not pm2_ok:
        print("   • Installation globale de PM2 via npm...")
        run_cmd("npm install -g pm2", exit_on_fail=False)
        pm2_ok = shutil.which("pm2") is not None

    if pm2_ok:
        print("   • Lancement des processus sous PM2...")
        run_cmd("pm2 delete all", exit_on_fail=False)
        run_cmd(f'pm2 start "{ecosystem_path}"', exit_on_fail=False)
        run_cmd("pm2 save", exit_on_fail=False)
        print("   ✓ Services démarrés sous PM2.")
    else:
        print("   ℹ️ PM2 n'est pas encore installé globalement.")
        print("      Vous pouvez le lancer manuellement avec : npm install -g pm2 && pm2 start ecosystem.config.js")

    # Pare-feu Windows automatique
    if IS_WINDOWS:
        try:
            print("   • Ajout des règles de pare-feu Windows pour les ports 3000 et 8000...")
            run_cmd('netsh advfirewall firewall add rule name="TMS_Frontend_3000" dir=in action=allow protocol=TCP localport=3000', exit_on_fail=False)
            run_cmd('netsh advfirewall firewall add rule name="TMS_Backend_8000" dir=in action=allow protocol=TCP localport=8000', exit_on_fail=False)
            print("   ✓ Règles pare-feu configurées.")
        except Exception:
            pass


def create_desktop_shortcut():
    """Crée un raccourci de démarrage sur le bureau Windows si possible."""
    if not IS_WINDOWS:
        return
    try:
        user_prof = os.environ.get("USERPROFILE", "")
        desktop = None
        for candidate in [
            Path(user_prof) / "Desktop",
            Path(user_prof) / "Bureau",
            Path(user_prof) / "OneDrive" / "Desktop",
            Path(user_prof) / "OneDrive" / "Bureau",
        ]:
            if candidate.exists():
                desktop = candidate
                break

        if desktop and desktop.exists():
            vbs_script = desktop / "Demarrer TMS EXPRESS.bat"
            with open(vbs_script, "w", encoding="utf-8") as f:
                f.write(f'@echo off\ncd /d "{ROOT_DIR}"\ncall start.bat\n')
            print(f"   ✓ Raccourci créé sur votre Bureau : {vbs_script}")
    except Exception:
        pass


def print_completion(server_host):
    print(f"""
=======================================================================
   🎉  INSTALLATION DU SERVEUR TERMINÉE AVEC SUCCÈS !
=======================================================================

   L'application est prête et accessible depuis n'importe quel ordinateur,
   tablette ou smartphone connecté au réseau :

   👉 Interface Utilisateur (Web) :  http://{server_host}:3000
   👉 Documentation API Backend   :  http://{server_host}:8000/docs

   Comptes initiaux du Hub (Personnel d'exploitation) :
   -------------------------------------------------------------------
   • Super Admin   : admin / admin123, manoela / manoela123
   • Superviseur   : superviseur / superviseur123
   • Quai (Agents) : agent1 / agent123, jeanpierre, patrick, rivah

   Flotte des livreurs de production :
   -------------------------------------------------------------------
   • 16 livreurs opérationnels enregistrés dans la table 'livreurs'
     (sans axe par défaut, sans compte de connexion utilisateur web)

   Commandes utiles pour administrer :
   -------------------------------------------------------------------
   • Démarrer manuellement : start.bat
   • Arrêter               : stop.bat
   • Vérifier l'état (PM2) : pm2 status
   • Voir les logs         : pm2 logs
=======================================================================
""")


def main():
    parser = argparse.ArgumentParser(description="Installateur Serveur TMS EXPRESS 5.0")
    parser.add_argument("--auto", "-y", action="store_true", help="Mode automatique sans saisie manuelle")
    parser.add_argument("--host", type=str, default="", help="Adresse IP ou nom de domaine du serveur")
    parser.add_argument("--db-url", type=str, default="", help="URL de la base de données PostgreSQL")
    parser.add_argument("--skip-build", action="store_true", help="Sauter la compilation Next.js")
    parser.add_argument("--skip-db", action="store_true", help="Sauter l'initialisation de la base PostgreSQL")
    parser.add_argument(
        "--recreate-db",
        action="store_true",
        default=True,
        help="Recréer la base de données PostgreSQL à neuf pour un démarrage propre (défaut: True)",
    )
    parser.add_argument(
        "--no-recreate-db",
        action="store_false",
        dest="recreate_db",
        help="Conserver les tables existantes sans recréer la base",
    )
    args = parser.parse_args()

    print_banner()
    step_1_check_prerequisites()
    server_host, database_url = step_2_configure_network_and_env(args)
    py_exe = step_3_setup_backend_venv()
    database_ready = step_4_init_database(py_exe, args, database_url=database_url)
    if not database_ready:
        print("\n❌ ERREUR : La base PostgreSQL n'a pas pu être initialisée.")
        print("   Corrigez PostgreSQL et relancez install.bat.")
        sys.exit(1)
    step_5_build_frontend(args)
    step_6_setup_pm2(server_host)
    create_desktop_shortcut()
    print_completion(server_host)


if __name__ == "__main__":
    main()

