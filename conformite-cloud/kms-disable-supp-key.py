#!/usr/bin/env python3
"""
===============================================================================
Script: remediate_kms_cmk_not_scheduled_for_deletion.py
===============================================================================
Description:
    Ce script parcourt toutes les clés KMS dans la région spécifiée et vérifie
    si leur état est "PendingDeletion" (c'est-à-dire qu'elles sont programmées pour être supprimées).
    Pour chaque clé dans cet état, le script annule la suppression programmée en appelant 
    CancelKeyDeletion.
    
Usage:
    python remediate_kms_cmk_not_scheduled_for_deletion.py

Auteur: Votre Nom
Date: 2025-02-14
===============================================================================
"""

import boto3
from botocore.exceptions import ClientError

# Configuration
REGION = "us-east-1"

def get_all_kms_keys():
    """
    Récupère toutes les clés KMS dans la région spécifiée.
    
    Returns:
        list: Liste des clés sous forme de dictionnaires contenant l'ID de la clé.
    """
    kms = boto3.client("kms", region_name=REGION)
    keys = []
    paginator = kms.get_paginator("list_keys")
    for page in paginator.paginate():
        keys.extend(page.get("Keys", []))
    return keys

def cancel_key_deletion_for_key(key_id):
    """
    Annule la suppression programmée pour la clé KMS identifiée par key_id.
    
    Parameters:
        key_id (str): L'ID de la clé KMS.
    """
    kms = boto3.client("kms", region_name=REGION)
    try:
        response = kms.cancel_key_deletion(KeyId=key_id)
        print(f"Suppression annulée pour la clé {key_id}.")
    except ClientError as e:
        print(f"Erreur lors de l'annulation de la suppression pour la clé {key_id}: {e}")

def remediate_keys_pending_deletion():
    """
    Parcourt toutes les clés KMS et annule la suppression programmée pour celles dont l'état est 'PendingDeletion'.
    """
    kms = boto3.client("kms", region_name=REGION)
    keys = get_all_kms_keys()
    print(f"{len(keys)} clés KMS trouvées.")
    for key in keys:
        key_id = key.get("KeyId")
        try:
            response = kms.describe_key(KeyId=key_id)
            key_state = response["KeyMetadata"].get("KeyState")
            if key_state == "PendingDeletion":
                print(f"La clé {key_id} est en attente de suppression (KeyState: {key_state}). Annulation...")
                cancel_key_deletion_for_key(key_id)
            else:
                print(f"La clé {key_id} est dans l'état '{key_state}'.")
        except ClientError as e:
            print(f"Erreur lors de la description de la clé {key_id}: {e}")

def main():
    print("=== Démarrage de la remédiation des clés KMS programmées pour suppression ===")
    remediate_keys_pending_deletion()
    print("=== Remédiation terminée ===")

if __name__ == "__main__":
    main()
