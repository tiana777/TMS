export interface CashCollectionParcel {
  merchandise_amount: number;
  delivery_fee: number;
  total_to_collect: number;
  status: string;
  encaissement_lieu?: string | null;
  frais_prepayes_vendeur?: boolean;
  repartition_vendeur?: string | null;
  montant_encaisse_livreur?: number | null;
  montant_encaisse_vendeur?: number | null;
  observation?: string | null;
}

export interface ParcelCollectionSplit {
  courierMerchandise: number;
  courierFee: number;
  vendorMerchandise: number;
  vendorFee: number;
  siegeMerchandise: number;
  siegeFee: number;
}

export interface RecordedParcelCollections {
  total: number;
  courier: number;
  vendor: number;
  siege: number;
}

const collectedStatuses = new Set([
  "ENCAISSE",
  "LIVRE_ENCAISSE",
  "CLOTURE_CAISSE",
  "SOUS_TRAITE",
]);

export function calculateParcelCollectionSplit(
  parcel: CashCollectionParcel,
  merchandiseAmount = parcel.merchandise_amount,
): ParcelCollectionSplit {
  const fee = parcel.frais_prepayes_vendeur ? 0 : parcel.delivery_fee || 0;
  const split: ParcelCollectionSplit = {
    courierMerchandise: 0,
    courierFee: 0,
    vendorMerchandise: 0,
    vendorFee: 0,
    siegeMerchandise: 0,
    siegeFee: 0,
  };
  const location = parcel.encaissement_lieu || "LIVREUR";

  if (location === "SIEGE") {
    split.siegeMerchandise = merchandiseAmount;
    split.siegeFee = fee;
  } else if (location === "DIRECT_VENDEUR") {
    const distribution = parcel.repartition_vendeur || "COD_SEUL";
    if (distribution === "COD_SEUL") {
      split.vendorMerchandise = merchandiseAmount;
      split.courierFee = fee;
    } else if (distribution === "FRAIS_SEUL") {
      split.courierMerchandise = merchandiseAmount;
      split.vendorFee = fee;
    } else if (distribution === "TOUT_VENDEUR") {
      split.vendorMerchandise = merchandiseAmount;
      split.vendorFee = fee;
    } else {
      throw new Error(`Répartition d'encaissement vendeur inconnue : ${distribution}`);
    }
  } else if (location === "LIVREUR") {
    split.courierMerchandise = merchandiseAmount;
    split.courierFee = fee;
  } else {
    throw new Error(`Lieu d'encaissement inconnu : ${location}`);
  }

  return split;
}

export function getCourierDueAmount(parcel: CashCollectionParcel): number {
  if ((parcel.encaissement_lieu || "LIVREUR") === "SIEGE") return 0;
  if (parcel.montant_encaisse_livreur != null) return parcel.montant_encaisse_livreur;

  const split = calculateParcelCollectionSplit(parcel);
  return split.courierMerchandise + split.courierFee;
}

export function getRecordedParcelCollections(
  parcel: CashCollectionParcel,
): RecordedParcelCollections {
  const location = parcel.encaissement_lieu || "LIVREUR";
  const confirmed = collectedStatuses.has(parcel.status);
  const hasRecordedSplit =
    parcel.montant_encaisse_livreur != null || parcel.montant_encaisse_vendeur != null;

  if (location === "SIEGE" && confirmed) {
    return {
      total: parcel.total_to_collect || 0,
      courier: 0,
      vendor: 0,
      siege: parcel.total_to_collect || 0,
    };
  }

  if (hasRecordedSplit) {
    const courier = parcel.montant_encaisse_livreur || 0;
    const vendor = parcel.montant_encaisse_vendeur || 0;
    return { total: courier + vendor, courier, vendor, siege: 0 };
  }

  if (!confirmed) return { total: 0, courier: 0, vendor: 0, siege: 0 };

  const split = calculateParcelCollectionSplit(parcel);
  const courier = split.courierMerchandise + split.courierFee;
  const vendor = split.vendorMerchandise + split.vendorFee;
  const siege = split.siegeMerchandise + split.siegeFee;
  return { total: courier + vendor + siege, courier, vendor, siege };
}

export function getVendorCodCollectedAmount(parcel: CashCollectionParcel): number {
  const vendorCollected = getRecordedParcelCollections(parcel).vendor;
  if (vendorCollected <= 0 || parcel.repartition_vendeur === "FRAIS_SEUL") return 0;

  const merchandise = Math.max(0, parcel.merchandise_amount || 0);
  const fee = parcel.frais_prepayes_vendeur ? 0 : Math.max(0, parcel.delivery_fee || 0);
  const vendorMerchandiseCollected =
    parcel.repartition_vendeur === "TOUT_VENDEUR"
      ? vendorCollected - fee
      : vendorCollected;

  return Math.min(merchandise, Math.max(0, vendorMerchandiseCollected));
}

export function getVendorPrepaidAmount(parcel: CashCollectionParcel): number {
  const match = parcel.observation?.match(
    /Paiement intégral au cybermarchand[^|]*?\(COD initial ([\d\s,.]+) Ar neutralisé/i,
  );
  if (!match) return 0;

  const amount = Number(match[1].replace(/\s/g, "").replace(",", "."));
  if (!Number.isFinite(amount) || amount < 0) {
    throw new Error("Montant prépayé au cybermarchand invalide dans l'observation du colis.");
  }
  return amount;
}
