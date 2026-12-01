# PROMPTS D'IMPLÉMENTATION — 7 AMENDEMENTS CDC v5.1.0

---

## A1 — Date de réception modifiable (Écran 01)

### Backend
**Fichiers à modifier :**
- `backend/app/application/dtos/parcel_dtos.py` — Ajouter `date_reception: date` dans `ParcelCreateDTO` / `ParcelBatchCreateDTO`
- `backend/app/application/use_cases/parcel_use_cases.py` — Validation dans `create_parcel` / `create_batch` :
  - `date_reception >= today` (pas de passé)
  - `date_reception <= today + max_future_days` (param `parametres_systeme.max_future_days`, défaut 30)
- `backend/app/application/use_cases/parcel_use_cases.py` — `update_parcel` : RBAC (Superviseur/Admin seulement) + audit_log `"Correction date de réception"`
- `backend/app/domain/repositories/parcel_repository.py` — `list_by_date_reception` pour filtrage tournées

### Frontend (`frontend/src/app/inbound/page.tsx`)
- Input `type="date"` par colis dans la grille
- `min={todayISO}`, `max={todayPlus30ISO}`
- Défaut = `todayISO`
- Validation visuelle rouge + tooltip si hors bornes
- Format affichage `DD/MM/YYYY` via `formatDateFR()`

### Tests (pytest)
```python
# T-A1-01: date = today → 201
# T-A1-02: date = today - 1 → 400 "Date ne peut pas être dans le passé"
# T-A1-03: date = today + 31 → 400 "Date trop lointaine (max 30 jours)"
# T-A1-04: PATCH par Réceptionniste → 403 ; par Superviseur → 200 + audit_log
```

---

## A2 — Nom expéditeur au pointage (Écran 05)

### Backend
- `ParcelPointageDTO` / response : ajouter `expediteur_nom` (jointure `VENDEURS.nom` si `colis.expediteur_nom` null)
- `ParcelUseCases.get_parcels_for_pointage` : inclure `expediteur_nom` dans SELECT

### Frontend (`frontend/src/app/pointage/page.tsx`)
- Colonne "Expéditeur" : `parcel.expediteur_nom` (troncature + tooltip)
- Barre de recherche : filtre `expediteur_nom` (debounced, case-insensitive)
- Responsive : masquée < 640px, accessible via drawer

### Tests (Cypress)
```typescript
// T-A2-01: Colonne Expéditeur visible et peuplée
// T-A2-02: Recherche par nom expéditeur filtre les lignes
```

---

## A3 — Colonne `designation` obligatoire import (Écran 02)

### Backend
- `ImportService.parse_file` : vérifier présence colonne `designation` → erreur bloquante si absente
- `ImportService.validate_row` : rejeter ligne si `designation` vide → motif `"Désignation manquante"`
- Template officiel : générer `template_import_v1.1.xlsx` avec colonnes `nom, telephone, adresse, cod, fee, designation, axe_code`

### Frontend (`frontend/src/app/import/page.tsx`)
- Prévisualisation : colonne "Désignation" visible, rouge si vide
- Bouton téléchargement template → `template_import_v1.1.xlsx`
- Message erreur : `"Colonne « designation » obligatoire absente du fichier"`

### Tests
```python
# T-A3-01: Import sans colonne designation → rejet complet
# T-A3-02: Import avec designation vide → ligne rejetée prévisualisation
# T-A3-03: Import avec designation valide → persistée
```

---

## A4 — 3 blocs feuille route + frais retour (Écran 04)

### Backend
**Nouveau service :** `backend/app/domain/services/frais_retour_service.py`
```python
class FraisRetourService:
    def calculate(self, parcel, regle, params) -> float:
        if not params.get('feature_frais_retour_enabled', True): return 0.0
        if regle == FraisRetourRegle.FIXE: return float(params.get('frais_retour_montant_fixe', 2000))
        if regle == FraisRetourRegle.POURCENTAGE: 
            return round(parcel.frais_livraison * float(params.get('frais_retour_pourcentage', 50)) / 100)
        if regle == FraisRetourRegle.BAREME_PAR_AXE:
            bareme = json.loads(params.get('frais_retour_bareme_par_axe', '{}'))
            return float(bareme.get(parcel.axe, 2000))
        return 0.0
```

- `ParcelUseCases.update_status` : si transition `ANNULE_RETOUR` ou `REPORTE` (imputable livreur) → calculer `frais_retour` + persister
- `TourneeUseCases.cloture_caisse` : inclure `SUM(frais_retour)` dans `total_theorique_du`
- `ParametreSystemeRepository` : CRUD + `get(key)` avec cache

### Frontend (`RoadmapA4Landscape.tsx` + ticket 80mm)
- 3 blocs distincts par colis : Prix Marchandise \| Frais Livraison \| Frais Retour
- Total à encaisser = `merchandise + frais_livraison` (sans frais retour si livré)
- Ligne "Frais de retour" seulement si `parcel.frais_retour > 0`
- Total fin tournée = `SUM(merchandise + frais_livraison) + SUM(frais_retour sur retours)`
- Admin (Écran 10) : section "Frais de retour" avec select règle + champs dynamiques + feature flag

### Tests
```python
# T-A4-01: Feuille route affiche 3 blocs distincts
# T-A4-02: ANNULE_RETOUR → frais_retour calculé (FIXE/POURCENTAGE/BAREME)
# T-A4-03: REPORTE client → frais_retour = 0
# T-A4-04: Clôture caisse intègre SUM(frais_retour)
```

---

## A5 — Choix explicite `axe_code` import (Écran 02)

### Backend
- `ParsedParcelRow` : ajouter `axe_code?: string`, `isAxisFallback: boolean`
- `ImportService.detect_axis` : retourne `{ axis, isFallback: true }` si pas correspondance exacte
- `ImportService.validate_rows` : marquer lignes `isAxisFallback = true` → avertissement UI

### Frontend (`frontend/src/app/import/page.tsx`)
- Colonne "Axe" en prévisualisation : badge `⚠ Suggéré` si `isAxisFallback`
- Checkbox "J'accepte l'axe suggéré" par ligne en fallback, requise avant validation
- Groupe axes dans sélecteur : `🛵 Réseau Urbain` + `🚐 Expéditions Nationales (Province)`
- Validation finale : bloquer si lignes fallback non cochées

### Tests
```python
# T-A5-01: Import sans axe_code → warning fallback non silencieux
# T-A5-02: Import avec AXE_PROVINCE → persisté correctement
# T-A5-03: Import avec axe invalide → ligne rejetée
```

---

## A6 — Création inline expéditeur import (Écran 02)

### Backend
- `VendorUseCases.create_vendor_from_import(dto)` : crée `VENDEURS` + écrit `audit_log` (`CREATE_VENDEUR_VIA_IMPORT`)
- `VendorUseCases.find_duplicate(phone, name)` : recherche téléphone normalisé + fuzzy name
- `ImportService.resolve_vendor` : si inconnu → propose création ; si doublon → alerte avec choix

### Frontend (`frontend/src/app/import/page.tsx`)
- Modale `modal-create-expediteur` : type (CYBERMARCHAND/PARTICULIER/ENTREPRISE), nom, téléphone, adresse, contact référent
- Détection doublon : pré-remplissage + avertissement "Expéditeur similaire trouvé : [X] — Utiliser existant / Créer quand même"
- Droits : affiché seulement si user.role ∈ {RECEPTIONNISTE, SUPERVISEUR}

### Tests
```python
# T-A6-01: Import expéditeur inexistant → modale création fonctionnelle
# T-A6-02: Création avec téléphone existant → alerte doublon
# T-A6-03: Création tracée dans audit_log (CREATE_VENDEUR_VIA_IMPORT)
```

---

## A7 — Bouton Assigner grisé initial (Écran 03)

### Frontend (`frontend/src/app/dispatch/page.tsx`)
```tsx
const canAssign = selectedCourierId && 
                  selectedParcelIds.length > 0 && 
                  selectedParcelIds.length <= (selectedCourier?.capacite_max_colis || 30);

const disabledReason = !selectedCourierId ? "Aucun livreur sélectionné"
                    : selectedParcelIds.length === 0 ? "Aucun colis sélectionné"
                    : selectedParcelIds.length > (selectedCourier?.capacite_max_colis || 30) 
                      ? `Surcharge : ${selectedParcelIds.length} / 30 colis max`
                    : null;

<button 
  disabled={!canAssign} 
  title={disabledReason || undefined}
  data-cy="btn-assign"
>
  Assigner
</button>
```

- État initial : aucun livreur, aucun colis → **grisé** + tooltip `"Aucun livreur sélectionné"`
- Livreur seul → grisé `"Aucun colis sélectionné"`
- Colis seuls → grisé `"Aucun livreur sélectionné"`
- Valide (livreur + colis + capacité OK) → **actif**
- Surcharge → grisé + tooltip `"Surcharge : X / 30 colis max"`

### Tests (Cypress)
```typescript
// T-A7-01: Ouverture Écran 03 → bouton grisé, livreur vide
// T-A7-02: Sélection livreur seul → bouton grisé
// T-A7-03: Sélection livreur + colis → bouton actif
// T-A7-04: Désélection livreur → re-grisé
// T-A7-05: Surcharge (31 colis) → grisé + tooltip
```

---

## ORDRE D'EXÉCUTION

```
P0 (1j)  → Migration PG (migration_v5.1.0.sql) + Modèles ORM
P1 (3j)  → A1 + A3 + A5 + A6 (Écrans 01 & 02)
P2 (0.5j)→ A2 (Écran 05)
P3 (2j)  → A4 (Écran 04 + service frais retour + admin)
P4 (0.5j)→ A7 (Écran 03)
P5 (2j)  → 23 tests (pytest + Cypress) + non-régression
P6 (0.5j)→ Doc CDC v5.1.0 + template v1.1.xls + changelog
```

---

## DÉPENDANCES CRITIQUES

- `parametres_systeme` (P0) requis pour A1 (`max_future_days`), A4 (`frais_retour_*`), A7 (`capacite_max_colis_absolue`)
- `audit_log` (P0) requis pour A1 (correction date), A6 (création vendor)
- `colis.frais_retour` (P0) requis pour A4 (feuille route, calcul caisse)
- Nettoyer `axis_detector.py` : supprimer `PROVINCE_AXIS_KEYWORDS` (Option 1 validée)