#!/usr/bin/env python3
"""
================================================================================
       S3 Version & Lifecycle Compliance Fixer for s3-version-lifecycle-policy-check
================================================================================
Description:
  - Vérifie si les buckets S3 sont versionnés.
  - Vérifie s'il existe une lifecycle policy.
  - Si versioning/lifecycle absent => corrige automatiquement.
  - Affiche un tableau AVANT & APRÈS correction.
  - Permet à l'utilisateur de choisir des buckets spécifiques à corriger.
  
Auteur: DevSecOps Ninja
Date: 2025
"""

import boto3
from botocore.exceptions import ClientError
from tabulate import tabulate

# Configuration
REGION = "us-east-1"
s3_client = boto3.client("s3", region_name=REGION)

def list_s3_buckets():
    """Retourne la liste de tous les buckets."""
    try:
        resp = s3_client.list_buckets()
        return [bucket["Name"] for bucket in resp["Buckets"]]
    except ClientError as e:
        print(f"❌ Erreur liste buckets : {e}")
        return []

def get_versioning_status(bucket):
    """Retourne le status de versioning du bucket."""
    try:
        resp = s3_client.get_bucket_versioning(Bucket=bucket)
        return resp.get("Status", "Disabled")
    except ClientError:
        return "Error"

def get_lifecycle_policy(bucket):
    """Vérifie s'il existe une lifecycle policy sur le bucket."""
    try:
        resp = s3_client.get_bucket_lifecycle_configuration(Bucket=bucket)
        # S'il n'y a pas d'exception, c'est qu'une policy existe
        rules = resp.get("Rules", [])
        if rules:
            return True, rules
        return False, []
    except ClientError as e:
        if "NoSuchLifecycleConfiguration" in str(e):
            return False, []
        else:
            print(f"❌ Erreur get lifecycle : {e}")
            return False, []

def display_buckets_state(buckets, title="ÉTAT S3 AVANT CORRECTION"):
    """Affiche l'état versioning/lifecycle pour chaque bucket en tableau."""
    table_data = []
    for b in buckets:
        version_status = get_versioning_status(b)
        has_lifecycle, _ = get_lifecycle_policy(b)
        table_data.append([b, version_status, "Oui" if has_lifecycle else "Non"])
    print(f"\n=== 🔍 {title} ===")
    print(tabulate(table_data, headers=["Bucket", "Versioning", "Lifecycle"], tablefmt="grid"))

def enable_versioning(bucket):
    """Active le versioning sur un bucket."""
    try:
        print(f"🚀 Activation du versioning pour {bucket}...")
        s3_client.put_bucket_versioning(
            Bucket=bucket,
            VersioningConfiguration={"Status": "Enabled"}
        )
        print(f"✅ Versioning activé pour {bucket}")
    except ClientError as e:
        print(f"❌ Erreur activation versioning {bucket} : {e}")

def create_lifecycle_policy(bucket):
    """Crée une lifecycle policy par défaut (30 jours)."""
    try:
        print(f"🚀 Création d'une lifecycle policy pour {bucket} (expire après 30j)...")
        policy = {
            "Rules": [
                {
                    "ID": "ExpireOldVersions",
                    "Status": "Enabled",
                    "Prefix": "",
                    "NoncurrentVersionExpiration": {"NoncurrentDays": 30}
                }
            ]
        }
        s3_client.put_bucket_lifecycle_configuration(
            Bucket=bucket,
            LifecycleConfiguration=policy
        )
        print(f"✅ Lifecycle policy créée pour {bucket}")
    except ClientError as e:
        print(f"❌ Erreur création lifecycle policy {bucket} : {e}")

def fix_s3_version_lifecycle(bucket=None):
    """Corrige la conformité s3-version-lifecycle-policy-check."""
    if bucket:
        buckets = [bucket]
    else:
        buckets = list_s3_buckets()
    
    if not buckets:
        print("Aucun bucket S3 détecté.")
        return

    display_buckets_state(buckets, "ÉTAT S3 AVANT CORRECTION")

    for b in buckets:
        version_status = get_versioning_status(b)
        if version_status != "Enabled":
            enable_versioning(b)

        has_lifecycle, _ = get_lifecycle_policy(b)
        if not has_lifecycle:
            create_lifecycle_policy(b)

    display_buckets_state(buckets, "ÉTAT S3 APRÈS CORRECTION")

def main():
    # Demander à l'utilisateur s'il veut corriger un seul bucket ou tous les buckets
    choice = input("Souhaitez-vous corriger un seul bucket ou tous les buckets ? (un seul/tous): ").strip().lower()
    
    if choice == "un seul":
        bucket = input("Entrez le nom du bucket à corriger : ").strip()
        fix_s3_version_lifecycle(bucket)
    elif choice == "tous":
        fix_s3_version_lifecycle()
    else:
        print("Choix invalide. Veuillez répondre par 'un seul' ou 'tous'.")

if __name__ == "__main__":
    main()
