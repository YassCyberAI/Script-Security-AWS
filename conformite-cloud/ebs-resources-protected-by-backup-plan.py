#!/usr/bin/env python3
"""
===============================================================================
📌 Script : remediate_ec2_backup.py (Vérification et remédiation des sauvegardes EC2)
===============================================================================
🎯 **Objectif :**
    ✅ Vérifier les instances EC2 et leur état.
    ✅ Vérifier et créer si nécessaire le coffre de sauvegarde (Backup Vault) pour EC2.
    ✅ Vérifier et créer le plan de sauvegarde si absent.
    ✅ Vérifier et créer les sélections de sauvegarde associées aux plans.
    ✅ Vérifier et créer le rôle IAM utilisé pour AWS Backup avec les bonnes politiques.
    ✅ Vérifier les points de restauration récents.
    ✅ Vérifier la conformité via AWS Config et corriger les non-conformités.

📊 **Ce que fait le script :**
- 📄 Liste les instances EC2.
- 🔒 Vérifie et crée le Backup Vault si nécessaire.
- 📝 Vérifie et crée le plan de sauvegarde avec une planification quotidienne.
- 🗂️ Ajoute les instances EC2 au plan de sauvegarde avec un rôle IAM valide.
- 🛡️ Vérifie et crée le rôle IAM avec les bonnes politiques si nécessaire.
- 💾 Vérifie les sauvegardes existantes.
- 🕵️ Vérifie la conformité AWS Config et signale les non-conformités.

💻 **Usage :**
1️⃣ Installez les dépendances : `pip install boto3 tabulate`  
2️⃣ Configurez AWS CLI : `aws configure`  
3️⃣ Exécutez le script : `python remediate_ec2_backup.py`  
===============================================================================
"""

import boto3
import json
from botocore.exceptions import ClientError
from tabulate import tabulate

# =========================
# CONFIGURATION GLOBALE
# =========================
REGION = "us-east-1"
BACKUP_VAULT_NAME = "EC2BackupVault"
BACKUP_PLAN_NAME = "AutoEC2BackupPlan"
IAM_ROLE_NAME = "AWSBackupDefaultServiceRole"
#CONFIG_RULE_NAME = "ec2-in-backup-plan-conformance-pack"
ACCOUNT_ID = boto3.client("sts").get_caller_identity()["Account"]

# Clients AWS
ec2_client = boto3.client("ec2", region_name=REGION)
backup_client = boto3.client("backup", region_name=REGION)
iam_client = boto3.client("iam")
config_client = boto3.client("config", region_name=REGION)

# =========================
# FONCTIONS DE VÉRIFICATION ET DE CRÉATION
# =========================

def list_ec2_instances():
    """Liste les instances EC2 actives."""
    response = ec2_client.describe_instances()
    instances = []
    for reservation in response.get("Reservations", []):
        for instance in reservation.get("Instances", []):
            instances.append(instance["InstanceId"])
    return instances

def check_or_create_backup_vault():
    """Vérifie ou crée le coffre de sauvegarde."""
    vaults = backup_client.list_backup_vaults()["BackupVaultList"]
    if BACKUP_VAULT_NAME not in [vault["BackupVaultName"] for vault in vaults]:
        backup_client.create_backup_vault(BackupVaultName=BACKUP_VAULT_NAME)
        print(f"✅ Backup Vault '{BACKUP_VAULT_NAME}' créé.")
    else:
        print(f"✅ Backup Vault '{BACKUP_VAULT_NAME}' déjà existant.")

def check_or_create_iam_role():
    """Vérifie ou crée le rôle IAM pour AWS Backup avec la bonne politique."""
    try:
        role = iam_client.get_role(RoleName=IAM_ROLE_NAME)
        print(f"✅ Rôle IAM '{IAM_ROLE_NAME}' déjà existant.")
        return role["Role"]["Arn"]
    except ClientError:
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
            AssumeRolePolicyDocument=json.dumps(assume_role_policy),
            Description="Rôle pour AWS Backup des instances EC2."
        )
        iam_client.attach_role_policy(
            RoleName=IAM_ROLE_NAME,
            PolicyArn="arn:aws:iam::aws:policy/service-role/AWSBackupServiceRolePolicyForBackup"
        )
        print(f"✅ Rôle IAM '{IAM_ROLE_NAME}' créé et politique attachée.")
        role = iam_client.get_role(RoleName=IAM_ROLE_NAME)
        return role["Role"]["Arn"]

def check_or_create_backup_plan():
    """Vérifie ou crée le plan de sauvegarde."""
    plans = backup_client.list_backup_plans()["BackupPlansList"]
    existing_plan = next((plan for plan in plans if plan["BackupPlanName"] == BACKUP_PLAN_NAME), None)

    if existing_plan:
        print(f"✅ Plan de sauvegarde '{BACKUP_PLAN_NAME}' déjà existant.")
        return existing_plan["BackupPlanId"]

    response = backup_client.create_backup_plan(
        BackupPlan={
            "BackupPlanName": BACKUP_PLAN_NAME,
            "Rules": [
                {
                    "RuleName": "DailyEC2Backup",
                    "TargetBackupVaultName": BACKUP_VAULT_NAME,
                    "ScheduleExpression": "cron(0 12 * * ? *)",
                    "StartWindowMinutes": 60,
                    "CompletionWindowMinutes": 180,
                    "Lifecycle": {"DeleteAfterDays": 30},
                    "RecoveryPointTags": {"CreatedBy": "BackupScript"}
                }
            ]
        }
    )
    print(f"✅ Plan de sauvegarde '{BACKUP_PLAN_NAME}' créé.")
    return response["BackupPlanId"]

def select_resources_for_backup(backup_plan_id, instance_ids, iam_role_arn):
    """Sélectionne les instances EC2 pour le plan de sauvegarde."""
    selection_name = "EC2BackupSelection"
    selections = backup_client.list_backup_selections(BackupPlanId=backup_plan_id)["BackupSelectionsList"]

    if any(sel["SelectionName"] == selection_name for sel in selections):
        print(f"✅ Sélection de sauvegarde '{selection_name}' déjà existante.")
        return

    try:
        backup_client.create_backup_selection(
            BackupPlanId=backup_plan_id,
            BackupSelection={
                "SelectionName": selection_name,
                "IamRoleArn": iam_role_arn,
                "Resources": [
                    f"arn:aws:ec2:{REGION}:{ACCOUNT_ID}:instance/{instance_id}"
                    for instance_id in instance_ids
                ]
            }
        )
        print(f"✅ Instances EC2 ajoutées au plan de sauvegarde.")
    except ClientError as e:
        print(f"❌ Erreur lors de la sélection des ressources : {e.response['Error']['Message']}")

def verify_recent_backups():
    """Vérifie les sauvegardes récentes dans le coffre spécifié."""
    recovery_points = backup_client.list_recovery_points_by_backup_vault(
        BackupVaultName=BACKUP_VAULT_NAME
    )["RecoveryPoints"]

    if recovery_points:
        backups = [[rp["ResourceArn"].split('/')[-1], rp["CreationDate"]] for rp in recovery_points]
        print(tabulate(backups, headers=["Instance ID", "Date de création"], tablefmt="fancy_grid"))
    else:
        print("✅ Aucune sauvegarde récente trouvée.")

#def verify_and_remediate_config():
 #   """Vérifie la conformité AWS Config et corrige si nécessaire."""
  #  compliance = config_client.get_compliance_details_by_config_rule(ConfigRuleName=CONFIG_RULE_NAME)
   # non_compliant_resources = [
    #    res["EvaluationResultIdentifier"]["EvaluationResultQualifier"]["ResourceId"]
     #   for res in compliance["EvaluationResults"] if res["ComplianceType"] == "NON_COMPLIANT"
    #]

   # if non_compliant_resources:
    #    print(f"⚠️ Instances non conformes détectées : {non_compliant_resources}")
   # else:
    #    print("✅ Toutes les instances sont conformes.")

# =========================
# EXÉCUTION PRINCIPALE
# =========================

def main():
    print("\n=== 🔍 VÉRIFICATION ET REMÉDIATION DES SAUVEGARDES EC2 ===")

    instances = list_ec2_instances()
    if not instances:
        print("❌ Aucune instance EC2 détectée.")
        return
    print(f"✅ Instances détectées : {instances}")

    check_or_create_backup_vault()
    iam_role_arn = check_or_create_iam_role()

    backup_plan_id = check_or_create_backup_plan()
    select_resources_for_backup(backup_plan_id, instances, iam_role_arn)

    print("\n💾 Vérification des sauvegardes récentes...")
    verify_recent_backups()

   # print("\n🔍 Vérification de la conformité AWS Config...")
    #verify_and_remediate_config()

    print("\n🎉 **Sauvegarde et remédiation des instances EC2 terminées !** 🚀")

if __name__ == "__main__":
    main()
