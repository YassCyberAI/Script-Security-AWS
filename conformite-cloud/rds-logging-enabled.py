#!/usr/bin/env python3
"""
===============================================================================
📌 Script: remediate_rds_logging.py
===============================================================================
🎯 Objectif :
    ✅ Vérifie toutes les instances RDS dans la région définie
    ✅ Liste celles qui **n'ont pas tous les logs activés**
    ✅ Active les logs manquants (**audit, slow query, error, general**)
    ✅ Force AWS Config à réévaluer la conformité

📌 Logs gérés :
    - "audit"
    - "slowquery"
    - "error"
    - "general"

📌 Usage :
    1️⃣ Configurer AWS CLI (`aws configure`)
    2️⃣ Exécuter : `python remediate_rds_logging.py`

📌 Variables :
    - REGION : Région AWS où exécuter la vérification
    - CONFIG_RULE_NAME : Nom de la règle AWS Config concernée

Auteur : DevSecOps Ninja 🦾
===============================================================================
"""

import boto3
import time
from botocore.exceptions import ClientError

# =========================
# CONFIGURATION
# =========================
REGION = "us-east-1"
#CONFIG_RULE_NAME = "rds-logging-enabled-conformance-pack-r0h2ockv8"
LOG_TYPES = ["audit", "slowquery", "error", "general"]

# Initialisation des clients AWS
rds_client = boto3.client("rds", region_name=REGION)
config_client = boto3.client("config", region_name=REGION)

# =========================
# FONCTIONS
# =========================

def list_rds_instances():
    """
    Liste toutes les instances RDS et affiche l’état des logs activés.
    """
    try:
        response = rds_client.describe_db_instances()
        instances = response.get("DBInstances", [])
        
        if not instances:
            print("✅ Aucune instance RDS détectée.")
            return []

        print("\n🔍 Instances RDS détectées :")
        print("-----------------------------------------------------------------")
        print("|   Instance ID   |   Logs Activés   |")
        print("-----------------------------------------------------------------")

        non_compliant_instances = []
        for instance in instances:
            instance_id = instance["DBInstanceIdentifier"]
            enabled_logs = instance.get("EnabledCloudwatchLogsExports", [])

            print(f"|  {instance_id.ljust(16)} |  {', '.join(enabled_logs) if enabled_logs else 'Aucun'} |")

            missing_logs = [log for log in LOG_TYPES if log not in enabled_logs]

            if missing_logs:
                non_compliant_instances.append({
                    "InstanceId": instance_id,
                    "MissingLogs": missing_logs
                })

        print("-----------------------------------------------------------------")
        return non_compliant_instances

    except ClientError as e:
        print(f"❌ Erreur lors de la récupération des instances RDS : {e}")
        return []

def enable_rds_logging(instance_id, missing_logs):
    """
    Active les logs CloudWatch manquants sur une instance RDS.
    """
    try:
        print(f"🚀 Activation des logs {', '.join(missing_logs)} pour {instance_id}...")
        rds_client.modify_db_instance(
            DBInstanceIdentifier=instance_id,
            CloudwatchLogsExportConfiguration={
                "EnableLogTypes": missing_logs
            },
            ApplyImmediately=True
        )
        print(f"✅ Logs activés pour {instance_id}.")
        return True

    except ClientError as e:
        print(f"❌ Erreur lors de l'activation des logs pour {instance_id} : {e}")
        return False

#def force_config_evaluation():
#    try:
 #       print("\n🔄 Forçage de la réévaluation AWS Config...")
  #      config_client.start_config_rules_evaluation(
   #         ConfigRuleNames=[CONFIG_RULE_NAME]
    #    )
     #   print("✅ Évaluation AWS Config déclenchée avec succès.")

    #except ClientError as e:
     #   print(f"❌ Erreur lors de la réévaluation AWS Config : {e}")

# =========================
# EXÉCUTION PRINCIPALE
# =========================

def main():
    print("\n=== 🔍 VÉRIFICATION DES LOGS RDS ===")

    # 1️⃣ Lister les instances RDS sans logs activés
    non_compliant_instances = list_rds_instances()
    
    if not non_compliant_instances:
        print("✅ Toutes les instances RDS sont conformes. Aucun changement nécessaire.")
        return

    # 2️⃣ Activer les logs manquants
    for instance in non_compliant_instances:
        enable_rds_logging(instance["InstanceId"], instance["MissingLogs"])

    # 3️⃣ Forcer AWS Config à réévaluer la conformité
    #force_config_evaluation()

    print("\n🎉 **Correction terminée !** 🚀")

if __name__ == "__main__":
    main()
