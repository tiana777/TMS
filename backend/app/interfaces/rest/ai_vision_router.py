"""Router pour la reconnaissance IA et Vision de listes/bordereaux de colis numérisés."""

import base64
import json
import os
import re
from typing import List, Optional
import httpx
from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status, Body, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from backend.app.core.config import settings
from backend.app.infrastructure.database.connection import get_db
from backend.app.infrastructure.persistence.models import ParametreSystemeORM, AIConsumptionLogORM

router = APIRouter(prefix="/manifests", tags=["AI Vision & OCR"])


class RecognizedParcelItem(BaseModel):
    tracking_number: Optional[str] = None
    recipient_name: str
    recipient_phone: str
    delivery_address: str
    merchandise_amount: int = 0
    delivery_fee: int = 4000
    observation: Optional[str] = None


class AIRecognitionResponse(BaseModel):
    status: str
    engine: str
    model: str
    parcels: List[RecognizedParcelItem]
    count: int
    message: str
    has_api_key: bool
    prompt_tokens: Optional[int] = 0
    completion_tokens: Optional[int] = 0
    total_tokens: Optional[int] = 0
    estimated_cost_usd: Optional[float] = 0.0


class AIRecognitionRequest(BaseModel):
    image_base64: Optional[str] = None
    images_base64: Optional[List[str]] = None
    custom_api_key: Optional[str] = None
    save_api_key: Optional[bool] = False
    is_sample: Optional[bool] = False


class AIConfigResponse(BaseModel):
    has_saved_key: bool
    masked_key: str
    api_key: str


class SaveAIConfigRequest(BaseModel):
    api_key: str


def get_persisted_gemini_key(db: Session) -> str:
    try:
        param = db.query(ParametreSystemeORM).filter(ParametreSystemeORM.code == "GEMINI_API_KEY").first()
        if param and param.valeur and param.valeur.strip():
            return param.valeur.strip()
    except Exception:
        pass
    return ""


def set_persisted_gemini_key(db: Session, key: str) -> None:
    cleaned = (key or "").strip()
    param = db.query(ParametreSystemeORM).filter(ParametreSystemeORM.code == "GEMINI_API_KEY").first()
    if not param:
        param = ParametreSystemeORM(
            code="GEMINI_API_KEY",
            valeur=cleaned,
            description="Clé d'API Google Gemini Vision persistée pour l'import de bordereaux",
        )
        db.add(param)
    else:
        param.valeur = cleaned
    db.commit()


@router.get("/ai-config", response_model=AIConfigResponse)
def get_ai_config(db: Session = Depends(get_db)):
    """Récupère l'état de la clé API Gemini persistée en base."""
    persisted = get_persisted_gemini_key(db)
    env_key = os.getenv("GEMINI_API_KEY") or getattr(settings, "GEMINI_API_KEY", "") or ""
    active = persisted or env_key.strip()
    masked = ""
    if active:
        masked = active[:6] + "..." + active[-4:] if len(active) > 10 else "***"
    return AIConfigResponse(
        has_saved_key=bool(active),
        masked_key=masked,
        api_key=persisted or active,
    )


@router.post("/ai-config")
def save_ai_config(req: SaveAIConfigRequest, db: Session = Depends(get_db)):
    """Enregistre de façon persistante la clé API Google Gemini dans la table des paramètres système."""
    cleaned = (req.api_key or "").strip()
    if "GEMINI_API_KEY=" in cleaned:
        cleaned = cleaned.split("GEMINI_API_KEY=")[-1].strip()
    cleaned = cleaned.strip('"\'`')
    set_persisted_gemini_key(db, cleaned)
    return {
        "status": "SUCCESS",
        "message": "Clé API Gemini enregistrée avec succès en base de données.",
        "has_saved_key": bool(cleaned),
    }


def log_ai_consumption(db: Session, model_name: str, prompt_tokens: int, completion_tokens: int, total_tokens: int, estimated_cost_usd: float, status: str = "SUCCESS", details: str = None):
    try:
        log = AIConsumptionLogORM(
            model_name=model_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            estimated_cost_usd=estimated_cost_usd,
            status=status,
            details=details,
        )
        db.add(log)
        db.commit()
    except Exception:
        db.rollback()


@router.get("/ai-consumption")
def get_ai_consumption(db: Session = Depends(get_db)):
    """Récupère l'historique des consommations d'API IA et les totaux (tokens et coût USD)."""
    try:
        logs = db.query(AIConsumptionLogORM).order_by(AIConsumptionLogORM.timestamp.desc()).limit(150).all()
        total_calls = len(logs)
        total_prompt_tokens = sum(l.prompt_tokens for l in logs)
        total_completion_tokens = sum(l.completion_tokens for l in logs)
        total_tokens = sum(l.total_tokens for l in logs)
        total_cost_usd = round(sum(l.estimated_cost_usd for l in logs), 6)

        return {
            "status": "SUCCESS",
            "summary": {
                "total_calls": total_calls,
                "total_prompt_tokens": total_prompt_tokens,
                "total_completion_tokens": total_completion_tokens,
                "total_tokens": total_tokens,
                "total_cost_usd": total_cost_usd,
            },
            "logs": [
                {
                    "id": l.id,
                    "timestamp": l.timestamp.isoformat(),
                    "model_name": l.model_name,
                    "prompt_tokens": l.prompt_tokens,
                    "completion_tokens": l.completion_tokens,
                    "total_tokens": l.total_tokens,
                    "estimated_cost_usd": l.estimated_cost_usd,
                    "status": l.status,
                    "details": l.details,
                }
                for l in logs
            ],
        }
    except Exception:
        return {
            "status": "SUCCESS",
            "summary": {
                "total_calls": 0,
                "total_prompt_tokens": 0,
                "total_completion_tokens": 0,
                "total_tokens": 0,
                "total_cost_usd": 0.0,
            },
            "logs": [],
        }


def decode_base64_image(b64_str: str) -> tuple[bytes, str]:
    mime_type = "image/jpeg"
    b64_clean = (b64_str or "").strip()
    if "," in b64_clean:
        header, encoded = b64_clean.split(",", 1)
        match = re.search(r"data:([^;]+);base64", header)
        if match:
            mime_type = match.group(1)
        raw_b64 = re.sub(r"\s+", "", encoded)
    else:
        raw_b64 = re.sub(r"\s+", "", b64_clean)

    # Compléter le padding si nécessaire
    missing_padding = len(raw_b64) % 4
    if missing_padding:
        raw_b64 += "=" * (4 - missing_padding)

    image_bytes = base64.b64decode(raw_b64)
    return image_bytes, mime_type


SAMPLE_PARCELS: List[RecognizedParcelItem] = [
    RecognizedParcelItem(
        tracking_number="BDR-9021",
        recipient_name="Rasoa Ravalomanana",
        recipient_phone="034 12 345 67",
        delivery_address="Analakely près pharmacie",
        merchandise_amount=45000,
        delivery_fee=3000,
        observation="Appeler à l'arrivée",
    ),
    RecognizedParcelItem(
        tracking_number="BDR-9022",
        recipient_name="Rakoto Jean",
        recipient_phone="032 45 678 90",
        delivery_address="Ankorondrano en face Total",
        merchandise_amount=60000,
        delivery_fee=4000,
        observation=None,
    ),
    RecognizedParcelItem(
        tracking_number="BDR-9023",
        recipient_name="Société Alpha",
        recipient_phone="033 78 901 23",
        delivery_address="Tanjombato zone Zital",
        merchandise_amount=120000,
        delivery_fee=5000,
        observation="Livraison bureau",
    ),
    RecognizedParcelItem(
        tracking_number="BDR-9024",
        recipient_name="Andry Randria",
        recipient_phone="034 99 888 77",
        delivery_address="Itaosy Cité",
        merchandise_amount=35000,
        delivery_fee=4000,
        observation=None,
    ),
    RecognizedParcelItem(
        tracking_number="BDR-9025",
        recipient_name="Bao Marie",
        recipient_phone="032 11 222 33",
        delivery_address="Sabotsy Namehana Marché",
        merchandise_amount=50000,
        delivery_fee=4000,
        observation="Matinée souhaitée",
    ),
]


async def get_candidate_models(client: httpx.AsyncClient, active_key: str) -> List[tuple[str, str]]:
    """
    Interroge l'API Google pour obtenir la liste exacte des modèles disponibles,
    et complète avec une liste de secours ordonnée par performance.
    Retourne une liste de tuples (api_version, model_name).
    """
    discovered: List[tuple[str, str]] = []

    # 1. Tenter d'interroger ListModels rapidement (timeout 3.5s)
    try:
        list_url = f"https://generativelanguage.googleapis.com/v1beta/models?key={active_key}"
        list_resp = await client.get(list_url, timeout=3.5)
        if list_resp.status_code == 200:
            data = list_resp.json()
            for m in data.get("models", []):
                methods = m.get("supportedGenerationMethods", [])
                if "generateContent" in methods:
                    m_name = m.get("name", "").replace("models/", "")
                    discovered.append(("v1beta", m_name))
        elif list_resp.status_code == 400:
            # Clé rejetée immédiatement
            err_text = list_resp.text
            if any(k in err_text for k in ["API key not valid", "API_KEY_INVALID", "key not valid"]):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "Clé API Gemini non valide (Erreur Google 400). "
                        "Vérifiez que votre clé commence par 'AIzaSy' et a été générée gratuitement sur Google AI Studio "
                        "(https://aistudio.google.com/app/apikey)."
                    ),
                )
    except HTTPException:
        raise
    except Exception:
        pass

    # Trier les modèles découverts selon la rapidité / multimodalité
    def sort_key(item: tuple[str, str]):
        name = item[1].lower()
        if "2.5-flash" in name:
            return 1
        if "2.0-flash" in name:
            return 2
        if "1.5-flash-latest" in name:
            return 3
        if "1.5-flash-002" in name:
            return 4
        if "1.5-flash-001" in name:
            return 5
        if "1.5-flash" in name:
            return 6
        if "flash" in name:
            return 7
        if "gemini-2" in name:
            return 8
        if "gemini-1.5" in name:
            return 9
        return 20

    discovered.sort(key=sort_key)

    # 2. Liste de secours (fallback) garantie avec les modèles Google 2025/2026
    fallbacks = [
        ("v1beta", "gemini-2.0-flash"),
        ("v1beta", "gemini-1.5-flash-latest"),
        ("v1", "gemini-1.5-flash"),
        ("v1beta", "gemini-1.5-flash-002"),
        ("v1beta", "gemini-1.5-flash-001"),
        ("v1beta", "gemini-2.5-flash"),
        ("v1beta", "gemini-1.5-pro"),
    ]

    all_candidates: List[tuple[str, str]] = []
    seen = set()
    for item in discovered + fallbacks:
        if item not in seen:
            seen.add(item)
            all_candidates.append(item)

    return all_candidates


async def process_manifest_recognition(
    image_bytes: Optional[bytes] = None,
    mime_type: str = "image/jpeg",
    image_items: Optional[List[tuple[bytes, str]]] = None,
    custom_api_key: Optional[str] = None,
    is_sample: bool = False,
) -> AIRecognitionResponse:
    if is_sample:
        return AIRecognitionResponse(
            status="SUCCESS",
            engine="SAMPLE_DEMO",
            model="sample-manifest",
            parcels=SAMPLE_PARCELS,
            count=len(SAMPLE_PARCELS),
            message="Données d'exemple chargées avec succès.",
            has_api_key=False,
            prompt_tokens=450,
            completion_tokens=180,
            total_tokens=630,
            estimated_cost_usd=0.000117,
        )

    raw_key = custom_api_key or os.getenv("GEMINI_API_KEY") or getattr(settings, "GEMINI_API_KEY", "")
    active_key = (raw_key or "").strip()
    # Nettoyage automatique des guillemets et préfixes fréquents
    if "GEMINI_API_KEY=" in active_key:
        active_key = active_key.split("GEMINI_API_KEY=")[-1].strip()
    active_key = active_key.strip('"\'`')
    if active_key.lower() in ("undefined", "null", "none", "", "test", "fake_key"):
        active_key = ""

    # Détection explicite de clé DeepSeek / OpenAI
    if active_key.startswith("sk-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Clé DeepSeek / OpenAI détectée (commence par 'sk-'). "
                "La reconnaissance photo / scan de bordereaux s'appuie sur Google Gemini Vision. "
                "Veuillez générer une clé gratuite sur Google AI Studio (https://aistudio.google.com/app/apikey) "
                "qui commence par 'AIzaSy'."
            ),
        )

    items_to_process: List[tuple[bytes, str]] = []
    if image_items:
        items_to_process.extend(image_items)
    elif image_bytes:
        items_to_process.append((image_bytes, mime_type))

    if not items_to_process:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Veuillez fournir au moins une image ou un scan numérisé.",
        )

    if not active_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Aucune clé API Google Gemini n'a été configurée. "
                "Pour garantir l'intégrité de vos données en production et éviter toute injection de données fictives, "
                "aucune fausse donnée de démonstration n'est générée. "
                "Veuillez renseigner et enregistrer votre clé Google AI Studio (commençant par 'AIzaSy') dans les paramètres."
            ),
        )

    # Préparation du prompt et des images d'extraction
    system_instruction = (
        "Tu es un assistant expert en logistique et reconnaissance optique pour TMS EXPRESS à Madagascar. "
        "Analyse avec précision la ou les photos/documents fournis représentant une liste de colis, des bordereaux d'expédition ou un manifeste. "
        "Extrais l'ensemble des colis détectés sous la forme d'un tableau JSON d'objets. "
        "Chaque objet doit comporter exactement ces clés :\n"
        "- tracking_number: (string ou null, ex: '1001', 'BDR-1002')\n"
        "- recipient_name: (string, nom du destinataire ou de l'entreprise)\n"
        "- recipient_phone: (string, numéro de téléphone malgache au format local ex: '0341234567')\n"
        "- delivery_address: (string, quartier, ville, repère de livraison)\n"
        "- merchandise_amount: (int, montant de la marchandise en Ariary MGA, 0 si port payé)\n"
        "- delivery_fee: (int, frais de livraison, généralement entre 3000 et 10000 Ar)\n"
        "- observation: (string ou null, notes ou créneaux horaires)\n\n"
        "Réponds EXCLUSIVEMENT avec le tableau JSON valide, sans texte d'introduction ni explications."
    )

    parts: List[dict] = [{"text": system_instruction}]
    for img_bytes, m_type in items_to_process:
        b64_data = base64.b64encode(img_bytes).decode("utf-8")
        parts.append({
            "inline_data": {
                "mime_type": m_type,
                "data": b64_data,
            }
        })

    payload = {
        "contents": [
            {
                "parts": parts,
            }
        ],
        "generationConfig": {
            "temperature": 0.1,
            "response_mime_type": "application/json",
        },
    }

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            candidates = await get_candidate_models(client, active_key)
            last_error = None
            successful_data = None
            used_model_info = "gemini-2.0-flash"

            for api_version, candidate_model in candidates:
                url = f"https://generativelanguage.googleapis.com/{api_version}/models/{candidate_model}:generateContent?key={active_key}"
                try:
                    resp = await client.post(url, json=payload)
                except httpx.RequestError as exc:
                    last_error = f"Erreur de connexion au modèle {candidate_model}: {str(exc)}"
                    continue

                if resp.status_code == 200:
                    successful_data = resp.json()
                    used_model_info = f"{candidate_model} ({api_version})"
                    break

                err_text = resp.text

                # Si erreur clé invalide, inutile d'essayer les autres modèles
                if resp.status_code == 400 and any(
                    k in err_text for k in ["API key not valid", "API_KEY_INVALID", "key not valid"]
                ):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=(
                            "Clé API Gemini non valide (Erreur Google 400). "
                            "Vérifiez que votre clé commence par 'AIzaSy' et a été générée gratuitement sur Google AI Studio "
                            "(https://aistudio.google.com/app/apikey). Si vous avez collé 'GEMINI_API_KEY=', ne conservez que les caractères de la clé."
                        ),
                    )

                if resp.status_code == 403:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail=(
                            "Accès refusé par Google (Erreur 403). Vérifiez que l'API 'Generative Language API' "
                            "est bien activée sur votre compte Google AI Studio / Google Cloud."
                        ),
                    )

                if resp.status_code == 429:
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="Quota d'appels Gemini dépassé temporairement (Erreur 429). Veuillez patienter quelques instants.",
                    )

                # Si 404 ou 400 (modèle non trouvé/supporté sur cette version), continuer vers le modèle suivant
                last_error = f"Modèle {candidate_model} ({resp.status_code}): {err_text[:120]}"
                continue

            if not successful_data:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Aucun modèle Gemini disponible n'a pu répondre. {last_error or ''}",
                )

            data = successful_data
            raw_text = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "[]")
            )

            # Nettoyer d'éventuels backticks markdown
            cleaned_json = re.sub(r"^```json\s*", "", raw_text.strip())
            cleaned_json = re.sub(r"\s*```$", "", cleaned_json)

            parsed = json.loads(cleaned_json)
            if not isinstance(parsed, list):
                if isinstance(parsed, dict) and "parcels" in parsed:
                    parsed = parsed["parcels"]
                else:
                    parsed = [parsed]

            parcels: List[RecognizedParcelItem] = []
            for item in parsed:
                parcels.append(
                    RecognizedParcelItem(
                        tracking_number=str(item.get("tracking_number") or ""),
                        recipient_name=str(item.get("recipient_name") or "Client"),
                        recipient_phone=str(item.get("recipient_phone") or ""),
                        delivery_address=str(item.get("delivery_address") or "Antananarivo"),
                        merchandise_amount=int(item.get("merchandise_amount") or 0),
                        delivery_fee=int(item.get("delivery_fee") or 4000),
                        observation=item.get("observation"),
                    )
                )

            usage = data.get("usageMetadata", {})
            prompt_tokens = int(usage.get("promptTokenCount") or 0)
            completion_tokens = int(usage.get("candidatesTokenCount") or 0)
            total_tokens = int(usage.get("totalTokenCount") or (prompt_tokens + completion_tokens))

            # Calcul du coût estimé en USD :
            # Google Gemini 1.5/2.0 Flash : $0.10 / million prompt tokens, $0.40 / million completion tokens
            cost_usd = (prompt_tokens * 0.00000010) + (completion_tokens * 0.00000040)
            estimated_cost_usd = round(cost_usd, 6)

            return AIRecognitionResponse(
                status="SUCCESS",
                engine="GEMINI_VISION",
                model=used_model_info,
                parcels=parcels,
                count=len(parcels),
                message=f"{len(parcels)} colis extraits avec succès par Gemini Vision ({used_model_info}).",
                has_api_key=True,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                estimated_cost_usd=estimated_cost_usd,
            )

    except json.JSONDecodeError as jde:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors du décodage du format JSON retourné par l'IA: {str(jde)}",
        )
    except httpx.RequestError as req_err:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Erreur de communication avec le service Gemini: {str(req_err)}",
        )


@router.post("/recognize-ai", response_model=AIRecognitionResponse)
async def recognize_manifest_form(
    file: Optional[UploadFile] = File(None),
    files: Optional[List[UploadFile]] = File(None),
    image_base64: Optional[str] = Form(None),
    images_base64: Optional[List[str]] = Form(None),
    custom_api_key: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    image_items: List[tuple[bytes, str]] = []

    if files:
        for f in files:
            b = await f.read()
            m = f.content_type or "image/jpeg"
            image_items.append((b, m))
    elif file:
        b = await file.read()
        m = file.content_type or "image/jpeg"
        image_items.append((b, m))
    elif images_base64:
        for b64 in images_base64:
            if b64:
                img_bytes, m_type = decode_base64_image(b64)
                image_items.append((img_bytes, m_type))
    elif image_base64:
        img_bytes, m_type = decode_base64_image(image_base64)
        image_items.append((img_bytes, m_type))

    active_key = (custom_api_key or "").strip() or get_persisted_gemini_key(db)

    res = await process_manifest_recognition(
        image_items=image_items,
        custom_api_key=active_key,
    )
    if res.status == "SUCCESS" and res.total_tokens and res.total_tokens > 0:
        log_ai_consumption(
            db=db,
            model_name=res.model or "gemini-flash",
            prompt_tokens=res.prompt_tokens or 0,
            completion_tokens=res.completion_tokens or 0,
            total_tokens=res.total_tokens or 0,
            estimated_cost_usd=res.estimated_cost_usd or 0.0,
            status="SUCCESS",
            details=f"{res.count} colis extraits (Form)",
        )
    return res


@router.post("/recognize-ai-json", response_model=AIRecognitionResponse)
async def recognize_manifest_json(
    req: AIRecognitionRequest = Body(...),
    db: Session = Depends(get_db),
):
    image_items: List[tuple[bytes, str]] = []

    if req.images_base64:
        for b64 in req.images_base64:
            if b64:
                try:
                    img_bytes, m_type = decode_base64_image(b64)
                    image_items.append((img_bytes, m_type))
                except Exception:
                    pass

    if not image_items and req.image_base64:
        try:
            img_bytes, m_type = decode_base64_image(req.image_base64)
            image_items.append((img_bytes, m_type))
        except Exception:
            pass

    # Résolution de la clé API active et persistance si demandée
    active_key = (req.custom_api_key or "").strip()
    if active_key:
        if req.save_api_key:
            set_persisted_gemini_key(db, active_key)
    else:
        active_key = get_persisted_gemini_key(db)

    res = await process_manifest_recognition(
        image_items=image_items,
        custom_api_key=active_key,
        is_sample=bool(req.is_sample),
    )
    if res.status == "SUCCESS" and res.total_tokens and res.total_tokens > 0:
        log_ai_consumption(
            db=db,
            model_name=res.model or "gemini-flash",
            prompt_tokens=res.prompt_tokens or 0,
            completion_tokens=res.completion_tokens or 0,
            total_tokens=res.total_tokens or 0,
            estimated_cost_usd=res.estimated_cost_usd or 0.0,
            status="SUCCESS",
            details=f"{res.count} colis extraits (JSON)",
        )
    return res
