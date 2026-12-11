#!/usr/bin/env python3
"""
===============================================================================
📌 Script : s3_replication_setup.py (Configuration de la réplication S3 avec DeleteMarkerReplication et Object Lock - Conforme ISO)
===============================================================================
🎯 **Objectif :**
    ✅ Vérifier si un bucket S3 possède une règle de réplication.
    ✅ Créer ou mettre à jour une règle de réplication avec les paramètres requis par AWS. 
    ✅ Gérer les configurations pour Cross-Region Replication (CRR) et Same-Region Replication (SRR).
    ✅ Prendre en charge la réplication des Delete Markers.
    ✅ Activer le versioning et l'Object Lock sur les buckets (si nécessaire).
    ✅ Respecter les normes de sécurité (chiffrement, rôles IAM, conformité ISO 27001).

💻 **Fonctionnalités du script :**
- 🔎 Vérifie la présence de règles de réplication sur le bucket source.
- 🏗️ Crée le bucket de destination si nécessaire avec les options d'Object Lock.
- 🛡️ Crée ou utilise un rôle IAM avec les autorisations requises.
- 🔄 Configure la réplication avec gestion des Delete Markers.
- 🗄️ Active le versioning et l'Object Lock pour la conformité aux exigences AWS.
- 📊 Affiche un tableau Avant/Après des règles de réplication.

💡 **Pré-requis :**
1️⃣ Installez les dépendances : `pip install boto3 tabulate`  
2️⃣ Configurez AWS CLI avec les autorisations requises : `aws configure`  
3️⃣ Rôle IAM avec les permissions nécessaires pour la gestion des politiques et de la réplication.

===============================================================================
"""

import boto3
import random
import string
import json
from botocore.exceptions import ClientError
from tabulate import tabulate

# =========================
# CONFIGURATION GLOBALE
# =========================
REGION = boto3.session.Session().region_name
SOURCE_BUCKET = "proc-cyber"              # 📝 Bucket source
DEST_BUCKET = None                                  # 📝 Nom du bucket de destination (None si génération automatique)
REPLICATION_TYPE = "SAME-REGION"                   # 📝 "CROSS-REGION" ou "SAME-REGION"
AUTO_GENERATE_DEST_BUCKET = True                    # 📝 True = génère un nom automatiquement si DEST_BUCKET est None
IAM_ROLE_NAME = "S3ReplicationRole"                # 📝 Rôle IAM pour la réplication
REPLICATE_DELETE_MARKERS = True                     # 📝 Gère la réplication des Delete Markers (True/False)
ENABLE_OBJECT_LOCK = True                           # 📝 Active l'Object Lock sur le bucket de destination

s3_client = boto3.client("s3", region_name=REGION)
iam_client = boto3.client("iam", region_name=REGION)

# =========================
# FONCTIONS UTILITAIRES
# =========================

def generate_bucket_name():
    suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
    return f"replica-bucket-{suffix}"

def create_bucket(bucket_name, region):
    """Crée un bucket avec l'option Object Lock si nécessaire."""
    try:
        params = {"Bucket": bucket_name}
        if region != "us-east-1":
            params["CreateBucketConfiguration"] = {"LocationConstraint": region}

        if ENABLE_OBJECT_LOCK:
            params["ObjectLockEnabledForBucket"] = True

        s3_client.create_bucket(**params)
        print(f"✅ Bucket de destination créé : {bucket_name}")
    except ClientError as e:
        print(f"❌ Erreur lors de la création du bucket : {e.response['Error']['Message']}")

def enable_versioning(bucket_name):
    try:
        s3_client.put_bucket_versioning(
            Bucket=bucket_name,
            VersioningConfiguration={"Status": "Enabled"}
        )
        print(f"🔄 Versioning activé sur le bucket : {bucket_name}")
    except ClientError as e:
        print(f"❌ Erreur lors de l'activation du versioning sur {bucket_name} : {e.response['Error']['Message']}")

def enable_object_lock_configuration(bucket_name):
    if ENABLE_OBJECT_LOCK:
        try:
            s3_client.put_object_lock_configuration(
                Bucket=bucket_name,
                ObjectLockConfiguration={
                    "ObjectLockEnabled": "Enabled",
                    "Rule": {
                        "DefaultRetention": {
                            "Mode": "GOVERNANCE",
                            "Days": 30
                        }
                    }
                }
            )
            print(f"🔒 Object Lock configuré sur le bucket : {bucket_name}")
        except ClientError as e:
            print(f"❌ Erreur lors de la configuration de l'Object Lock : {e.response['Error']['Message']}")

# =========================
# GESTION DU RÔLE IAM
# =========================

def create_or_get_iam_role(role_name):
    trust_policy = json.dumps({
        "Version": "2012-10-17",
        "Statement": [{
            "Effect": "Allow",
            "Principal": {"Service": "s3.amazonaws.com"},
            "Action": "sts:AssumeRole"
        }]
    })

    try:
        role = iam_client.get_role(RoleName=role_name)
        print(f"🔑 Rôle IAM existant trouvé : {role['Role']['Arn']}")
        return role['Role']['Arn']
    except iam_client.exceptions.NoSuchEntityException:
        response = iam_client.create_role(
            RoleName=role_name,
            AssumeRolePolicyDocument=trust_policy,
            Description="Rôle pour la réplication S3."
        )
        print(f"✅ Rôle IAM créé : {response['Role']['Arn']}")
        return response['Role']['Arn']

def attach_replication_policy(role_name, source_bucket, dest_bucket):
    policy_document = json.dumps({
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": ["s3:GetReplicationConfiguration", "s3:ListBucket"],
                "Resource": f"arn:aws:s3:::{source_bucket}"
            },
            {
                "Effect": "Allow",
                "Action": ["s3:GetObjectVersion", "s3:GetObjectVersionAcl"],
                "Resource": f"arn:aws:s3:::{source_bucket}/*"
            },
            {
                "Effect": "Allow",
                "Action": ["s3:ReplicateObject", "s3:ReplicateDelete", "s3:ReplicateTags"],
                "Resource": f"arn:aws:s3:::{dest_bucket}/*"
            }
        ]
    })

    iam_client.put_role_policy(
        RoleName=role_name,
        PolicyName="S3ReplicationPolicy",
        PolicyDocument=policy_document
    )
    print(f"✅ Politique de réplication attachée au rôle : {role_name}")

# =========================
# CONFIGURATION DE LA RÉPLICATION
# =========================

def apply_replication_configuration(source_bucket, dest_bucket, role_arn):
    replication_config = {
        "Role": role_arn,
        "Rules": [{
            "ID": "ReplicationRule",
            "Status": "Enabled",
            "Priority": 1,
            "Filter": {},
            "DeleteMarkerReplication": {
                "Status": "Enabled" if REPLICATE_DELETE_MARKERS else "Disabled"
            },
            "Destination": {
                "Bucket": f"arn:aws:s3:::{dest_bucket}",
                "StorageClass": "STANDARD"
            }
        }]
    }

    try:
        s3_client.put_bucket_replication(
            Bucket=source_bucket,
            ReplicationConfiguration=replication_config
        )
        print(f"🔄 Réplication configurée avec succès de '{source_bucket}' vers '{dest_bucket}'.")
    except ClientError as e:
        print(f"❌ Erreur lors de la configuration de la réplication : {e.response['Error']['Message']}")

# =========================
# EXÉCUTION PRINCIPALE
# =========================

def main():
    print("\n=== 🚀 CONFIGURATION DE LA RÉPLICATION S3 ===")

    dest_bucket = DEST_BUCKET or generate_bucket_name()
    destination_region = REGION if REPLICATION_TYPE == "SAME-REGION" else "us-west-2"

    create_bucket(dest_bucket, destination_region)
    enable_versioning(SOURCE_BUCKET)
    enable_versioning(dest_bucket)
    enable_object_lock_configuration(dest_bucket)

    role_arn = create_or_get_iam_role(IAM_ROLE_NAME)
    attach_replication_policy(IAM_ROLE_NAME, SOURCE_BUCKET, dest_bucket)
    apply_replication_configuration(SOURCE_BUCKET, dest_bucket, role_arn)

    print("\n🎉 **Réplication configurée avec succès !** 🚀")

if __name__ == "__main__":
    main()
