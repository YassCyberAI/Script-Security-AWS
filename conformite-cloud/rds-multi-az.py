#!/usr/bin/env python3
"""
===============================================================================
📌 Script: remediate_rds_multi_az.py
===============================================================================
🎯 Objectif :
    ✅ Vérifie toutes les instances RDS dans la région définie
    ✅ Liste celles qui n'ont **pas Multi-AZ activé**
    ✅ Active le Multi-AZ si l'instance est compatible
    ✅ Affiche un message si l'instance n'est **pas compatible**
    ✅ Force AWS Config à réévaluer la conformité

📌 Usage :
    1️⃣ Configurer AWS CLI (`aws configure`)
    2️⃣ Exécuter : `python remediate_rds_multi_az.py`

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
#CONFIG_RULE_NAME = "rds-multi-az-support-conformance-pack-r0h2ockv8"

# Initialisation des clients AWS
rds_client = boto3.client("rds", region_name=REGION)
config_client = boto3.client("config", region_name=REGION)

# =========================
# FONCTIONS
# =========================

def list_rds_instances():
    """
    Liste toutes les instances RDS et affiche leur état Multi-AZ.
    """
    try:
        response = rds_client.describe_db_instances()
        instances = response.get("DBInstances", [])
        
        if not instances:
            print("✅ Aucune instance RDS détectée.")
            return []

        print("\n🔍 Instances RDS détectées :")
        print("-------------------------------------------------")
        print("|   Instance ID   |   Multi-AZ Enabled   |")
        print("-------------------------------------------------")

        non_compliant_instances = []
        for instance in instances:
            instance_id = instance["DBInstanceIdentifier"]
            multi_az = instance["MultiAZ"]
            engine = instance["Engine"]
            instance_class = instance["DBInstanceClass"]

            print(f"|  {instance_id.ljust(16)} |  {str(multi_az).ljust(18)} |")

            if not multi_az:
                non_compliant_instances.append({
                    "InstanceId": instance_id,
                    "Engine": engine,
                    "InstanceClass": instance_class
                })

        print("-------------------------------------------------")
        return non_compliant_instances

    except ClientError as e:
        print(f"❌ Erreur lors de la récupération des instances RDS : {e}")
        return []

def check_multi_az_support(engine, instance_class):
    """
    Vérifie si le moteur de base de données et la classe d'instance supportent Multi-AZ.
    """
    unsupported_engines = ["aurora", "aurora-mysql", "aurora-postgresql"]
    
    if engine in unsupported_engines:
        return False
    
    return True

def enable_multi_az(instance_id, engine, instance_class):
    """
    Active Multi-AZ sur une instance RDS si elle est compatible.
    """
    if not check_multi_az_support(engine, instance_class):
        print(f"⚠ L'instance {instance_id} ({engine}) ne prend pas en charge Multi-AZ.")
        return False

    try:
        print(f"🚀 Activation du Multi-AZ pour {instance_id}...")
        rds_client.modify_db_instance(
            DBInstanceIdentifier=instance_id,
            MultiAZ=True,
            ApplyImmediately=True
        )
        print(f"✅ Multi-AZ activé pour {instance_id}.")
        return True

    except ClientError as e:
        print(f"❌ Erreur lors de la modification de {instance_id} : {e}")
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
    print("\n=== 🔍 VÉRIFICATION DES INSTANCES RDS MULTI-AZ ===")

    # 1️⃣ Lister les instances RDS sans Multi-AZ
    non_compliant_instances = list_rds_instances()
    
    if not non_compliant_instances:
        print("✅ Toutes les instances RDS sont conformes. Aucun changement nécessaire.")
        return

    # 2️⃣ Activer Multi-AZ sur les instances compatibles
    for instance in non_compliant_instances:
        enable_multi_az(instance["InstanceId"], instance["Engine"], instance["InstanceClass"])

    # 3️⃣ Forcer AWS Config à réévaluer la conformité
    #force_config_evaluation()

    print("\n🎉 **Correction terminée !** 🚀")

if __name__ == "__main__":
    main()
