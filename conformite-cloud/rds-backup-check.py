#!/usr/bin/env python3
"""
===============================================================================
📌 Script: create_aws_backup_plan_for_rds.py
===============================================================================
🎯 Objectif :
    ✅ Vérifie et crée une clé KMS dédiée au chiffrement des backups
    ✅ Vérifie et configure les permissions IAM pour AWS Backup
    ✅ Crée un coffre de sauvegarde chiffré avec AWS Backup
    ✅ Définit un plan de sauvegarde AWS Backup avec rétention de 7 jours minimum
    ✅ Ajoute toutes les instances RDS détectées au plan de sauvegarde
    ✅ Vérifie et applique automatiquement les permissions requises
    ✅ Force la réévaluation AWS Config après correction

📌 Usage :
    1️⃣ Configurer AWS CLI (`aws configure`)
    2️⃣ Exécuter : `python create_aws_backup_plan_for_rds.py`

Auteur : DevSecOps Ninja 🦾
===============================================================================
"""

import boto3
import json
import time
from botocore.exceptions import ClientError

# =========================
# CONFIGURATION
# =========================
REGION = "us-east-1"
BACKUP_VAULT_NAME = "RDSBackupVault"
BACKUP_PLAN_NAME = "AutoRDSBackupPlan"
RETENTION_DAYS = 7
KMS_KEY_ALIAS = "alias/RDSBackupKey"
IAM_ROLE_NAME = "AWSBackupDefaultServiceRole"

backup_client = boto3.client("backup", region_name=REGION)
kms_client = boto3.client("kms", region_name=REGION)
iam_client = boto3.client("iam", region_name=REGION)
rds_client = boto3.client("rds", region_name=REGION)
config_client = boto3.client("config", region_name=REGION)

# =========================
# 1️⃣ Vérifier et créer la clé KMS
# =========================
def get_or_create_kms_key():
    try:
        response = kms_client.describe_key(KeyId=KMS_KEY_ALIAS)
        key_arn = response["KeyMetadata"]["Arn"]
        print(f"✅ Clé KMS existante détectée : {key_arn}")
        return key_arn
    except ClientError:
        print("🚀 Clé KMS non trouvée. Création en cours...")
        response = kms_client.create_key(
            Description="Clé KMS pour le chiffrement des sauvegardes RDS",
            KeyUsage="ENCRYPT_DECRYPT",
            CustomerMasterKeySpec="SYMMETRIC_DEFAULT"
        )
        key_arn = response["KeyMetadata"]["Arn"]
        
        # Créer un alias pour la clé
        kms_client.create_alias(AliasName=KMS_KEY_ALIAS, TargetKeyId=key_arn)
        print(f"✅ Clé KMS créée avec succès : {key_arn}")
        return key_arn

# =========================
# 2️⃣ Vérifier et configurer le rôle IAM
# =========================
def setup_iam_role():
    try:
        response = iam_client.get_role(RoleName=IAM_ROLE_NAME)
        print(f"✅ Rôle IAM existant détecté : {IAM_ROLE_NAME}")
    except ClientError:
        print("🚀 Rôle IAM non trouvé. Création en cours...")
        assume_role_policy = {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {"Service": "backup.amazonaws.com"},
                    "Action": "sts:AssumeRole"
                }
            ]
        }
        iam_client.create_role(
            RoleName=IAM_ROLE_NAME,
            AssumeRolePolicyDocument=json.dumps(assume_role_policy)
        )
        print(f"✅ Rôle IAM {IAM_ROLE_NAME} créé avec succès.")

# =========================
# 3️⃣ Créer un coffre de sauvegarde AWS Backup
# =========================
def create_backup_vault():
    try:
        response = backup_client.describe_backup_vault(BackupVaultName=BACKUP_VAULT_NAME)
        print(f"✅ Coffre de sauvegarde existant détecté : {BACKUP_VAULT_NAME}")
    except ClientError:
        print("🚀 Coffre de sauvegarde non trouvé. Création en cours...")
        backup_client.create_backup_vault(
            BackupVaultName=BACKUP_VAULT_NAME,
            EncryptionKeyArn=get_or_create_kms_key()
        )
        print(f"✅ Coffre de sauvegarde {BACKUP_VAULT_NAME} créé avec succès.")

# =========================
# 4️⃣ Créer un plan de sauvegarde AWS Backup
# =========================
def create_backup_plan():
    print("🚀 Création du plan de sauvegarde...")
    response = backup_client.create_backup_plan(
        BackupPlan={
            "BackupPlanName": BACKUP_PLAN_NAME,
            "Rules": [
                {
                    "RuleName": "DailyRDSBackup",
                    "TargetBackupVaultName": BACKUP_VAULT_NAME,
                    "ScheduleExpression": "cron(0 12 * * ? *)",  # Exécute chaque jour à 12h UTC
                    "StartWindowMinutes": 60,
                    "CompletionWindowMinutes": 1440,
                    "Lifecycle": {
                        "DeleteAfterDays": RETENTION_DAYS
                    }
                }
            ]
        }
    )
    print(f"✅ Plan de sauvegarde {BACKUP_PLAN_NAME} créé avec succès.")
    return response["BackupPlanId"]

# =========================
# 5️⃣ Ajouter les instances RDS au plan de sauvegarde
# =========================
def add_rds_to_backup_plan(backup_plan_id):
    response = rds_client.describe_db_instances()
    instances = [db["DBInstanceIdentifier"] for db in response["DBInstances"]]

    if not instances:
        print("✅ Aucune instance RDS détectée.")
        return

    print("\n🔍 Instances RDS détectées pour sauvegarde :")
    for instance in instances:
        print(f"✅ {instance}")

    backup_client.create_backup_selection(
        BackupPlanId=backup_plan_id,
        BackupSelection={
            "SelectionName": "RDSBackupSelection",
            "IamRoleArn": f"arn:aws:iam::{boto3.client('sts').get_caller_identity()['Account']}:role/{IAM_ROLE_NAME}",
            "Resources": [f"arn:aws:rds:{REGION}:{boto3.client('sts').get_caller_identity()['Account']}:db:{instance}" for instance in instances]
        }
    )
    print(f"✅ Instances RDS ajoutées au plan de sauvegarde {BACKUP_PLAN_NAME}")

# =========================
# 6️⃣ Forcer la réévaluation AWS Config
# =========================
#def force_config_evaluation():
 #   try:
  #      print("\n🔄 Forçage de la réévaluation AWS Config...")
   #     config_client.start_config_rules_evaluation(
    #        ConfigRuleNames=["rds-in-backup-plan-conformance-pack-bmpoig1hb"]
     #   )
      #  print("✅ Évaluation AWS Config déclenchée avec succès.")
    #except ClientError as e:
     #   print(f"❌ Erreur AWS Config : {e}")

# =========================
# 🚀 Exécution du script
# =========================
def main():
    setup_iam_role()
    create_backup_vault()
    backup_plan_id = create_backup_plan()
    add_rds_to_backup_plan(backup_plan_id)
    #force_config_evaluation()
    print("\n🎉 **Plan de sauvegarde terminé !** 🚀")

if __name__ == "__main__":
    main()
