# SmartMed AI — Database Analysis & PostgreSQL Migration Report

Date: 2026-11-30

## 1. Analysis (before any modification)

### 1.1 Project structure

| Area | Location |
|---|---|
| Django project config | `meetings_planner/` (`settings.py`, `urls.py`, `wsgi.py`, `asgi.py`) |
| Main app | `smartmed/` (`models.py`, `views.py`, `auth_views.py`, `forms.py`, `admin.py`, `decorateurs.py`, `backends.py`, `tokens.py`) |
| Templates | `templates/smartmed/` (public pages + `auth/` pages) |
| Static assets | `static/css/smartmed.css`, `static/js/smartmed.js` |
| Local database file | `db.sqlite3` (repo root, git-ignored) |
| Dependencies | `requirements.txt` → Django 6.1.x, python-decouple 3.8 |

### 1.2 Current database

- **Engine:** SQLite 3, file `db.sqlite3` in the project root.
- **Location:** local machine only (`BASE_DIR / "db.sqlite3"`), **not cloud-hosted**.
- **Configuration:** `meetings_planner/settings.py`, `DATABASES` dict (hardcoded SQLite).
- **Database name:** file `db.sqlite3`.
- **Existing data:** 6 users in `auth_user`, 6 rows in `smartmed_profilutilisateur`
  (plus Django system tables: sessions, migrations, admin log, permissions).
- **Consequence:** every team member has their own isolated copy of the data.

### 1.3 Hardcoded secrets (found during analysis)

1. `SECRET_KEY` is hardcoded in `settings.py`.
2. `SMTP_HOST_USER = 'islemtk@gmail.com'` and `SMTP_HOST_PASSWORD = 'qvvy ykwf amoy yjqt'`
   (Gmail app password) are hardcoded in `settings.py` and committed to the repo.
3. `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` are absent from `.env`; `.env` only contains
   `SECRET_KEY`, `DEBUG`, `EMAIL_BACKEND`, `DEFAULT_FROM_EMAIL`,
   `EMAIL_VERIFICATION_TIMEOUT_HOURS`.
4. `MAILERS` (used in `settings.py`) is **not a Django setting**: the correct setting is
   `EMAIL_BACKEND` + `EMAIL_*`. Mail therefore never used the `.env` configuration.

These will be moved to environment variables during the migration (and the exposed
Gmail app password should be revoked/rotated by the project owner).

### 1.4 Static / mock / hardcoded data

All non-authentication data is hardcoded in `smartmed/views.py`:

| Constant | Content | Used by |
|---|---|---|
| `DOCTORS` | 6 doctors with ratings, reviews, hospital, availability, photo URLs | home, doctors, appointments, dashboards |
| `APPOINTMENTS` | 4 appointments (Alex Martin's) | appointments page, patient & doctor dashboards |
| `MEDICAL_RECORDS` | one patient dossier, allergies, conditions, consultations, prescriptions | medical records page |
| `DEPARTMENTS` | 8 specialties with doctor counts | home page |
| `CHAT_HISTORY` | fake AI conversation | AI assistant page |
| `DASHBOARD_STATS` | fake KPIs (1247 patients, €142,500 revenue, …) | mock dashboard |
| `DOCTOR_SCHEDULE` | fake daily schedule | mock dashboard |

`smartmed/auth_views.py` additionally hardcodes: `nb_consultations = 8`,
`nb_prescriptions = 1`, `prochain_rdv = 'Nov 18, 2026'`, `patients_aujourdhui = 12`,
`rdv_semaine = 47`, `rapports_attente = 5`, `note_moyenne = 4.8`, `rdv_aujourdhui = 93`,
`taux_satisfaction = '96%'`. Home page hero numbers (1,200+ patients, 48 doctors,
96% satisfaction) are hardcoded in the template.

`RendezVous`, `Consultation`, `Prescription`, `DossierMedical`, `Disponibilite`,
`Specialite` **do not exist as models** — only `ProfilUtilisateur` (role, phone, birth
date, address, bio, specialty, license, email_verified) is persisted.

The appointments and records pages are public (no login required) and the booking form
is JavaScript-only (`showBookingSuccess`) — **no database write happens**.

### 1.5 Features to preserve

- Login by email, email-verification flow and `EmailVerificationBackend`.
- Role-based decorators (`connexion_requise`, `role_requis`).
- New registrations default to `patient`.
- Admin-only role management (`vue_admin_gerer_medecin`).
- Existing routes, template design, navigation, CSS.

## 2. Migration plan

1. **Backup** `db.sqlite3` to `backups/` and export `auth.User` +
   `smartmed.ProfilUtilisateur` to JSON (`backups/users_profiles.json`).
2. **Configuration**: read `DATABASE_URL` from `.env` with python-decouple; fall back to
   SQLite when absent (keeps local/test usage working). Add `psycopg[binary]` to
   requirements. Remove hardcoded secrets; read SMTP credentials from env.
3. **Schema**: add models + migration:
   - `Specialite` (catalog of specialties/departments)
   - `ProfilUtilisateur` extra doctor fields (experience, hospital, rating, reviews,
     photo, fee, availability flag)
   - `Disponibilite` (doctor weekly availability)
   - `RendezVous` (patient ↔ doctor ↔ slot, status, type, location)
   - `DossierMedical` (one per patient, blood type, allergies, history)
   - `Consultation` (doctor, diagnosis, notes, linked appointment)
   - `Prescription` (drug, dosage, dates, status, doctor)
   - `MessageAssistant` (persisted AI-assistant chat)
4. **Seed** the specialty catalog through a data migration (reference data, not fake
   patients). A separate, optional `creer_donnees_demo` command can create demo
   doctors/appointments locally; it is **not** run on the shared cloud database.
5. **Data layer**: replace every mock constant with ORM queries; add real CRUD
   (book / confirm / cancel appointment, view record, add consultation/prescription).
6. **Privacy rules**:
   - Patients: own appointments, own dossier only.
   - Doctors: only patients linked by an appointment or consultation.
   - Admins: manage accounts/roles only, **no clinical record access**.
7. **Migrate** on Neon: `migrate`, then `loaddata backups/users_profiles.json`.
8. **Test**: connection check, CRUD smoke test on the cloud DB (rolled back),
   HTTP smoke test of dashboards, full Django test suite on SQLite.

### Rollback / backup strategy

- No cloud data is deleted. The Neon database starts empty and only receives schema +
  users from the JSON export.
- `db.sqlite3` is copied to `backups/db.sqlite3.<timestamp>.bak`; the original file is
  left untouched.
- To roll back: unset `DATABASE_URL`; the app returns to the untouched SQLite file.
