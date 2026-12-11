#!/usr/bin/env python3
"""
===============================================================================
Script: remediate_rds_port.py
===============================================================================
Description:
    Ce script parcourt toutes les instances RDS dans la région spécifiée et 
    modifie le port des instances qui utilisent le port par défaut 3306 en 4048.
    Pour appliquer cette modification, le script utilise la méthode ModifyDBInstance
    avec le paramètre DBPortNumber, puis redémarre l'instance afin d'appliquer le changement.
    Le script attend que l'instance revienne à l'état "available" et affiche un tableau
    récapitulatif indiquant le port avant et après modification.
    
    ATTENTION : Cette opération provoque un redémarrage de l'instance RDS, ce qui peut entraîner
    une interruption temporaire du service.
    
Usage:
    Configurez vos identifiants AWS et exécutez:
        python remediate_rds_port.py
===============================================================================
"""

import boto3
import time
from botocore.exceptions import ClientError
from tabulate import tabulate

# =========================
# CONFIGURATION
# =========================
REGION = "us-east-1"
TARGET_OLD_PORT = 3306  # Port par défaut à changer
TARGET_NEW_PORT = 4048  # Nouveau port à appliquer
POLL_INTERVAL = 30      # Intervalle en secondes entre vérifications d'état
TIMEOUT = 600           # Délai maximum en secondes pour attendre que l'instance soit "available"
# =========================

rds_client = boto3.client("rds", region_name=REGION)

def list_rds_instances():
    """Liste toutes les instances RDS dans la région."""
    instances = []
    try:
        paginator = rds_client.get_paginator("describe_db_instances")
        for page in paginator.paginate():
            instances.extend(page.get("DBInstances", []))
    except ClientError as e:
        print(f"❌ Erreur lors de la récupération des instances RDS: {e}")
    return instances

def modify_instance_port(db_instance_identifier, new_port):
    """
    Modifie l'instance RDS pour changer son port.
    Utilise DBPortNumber au lieu de "Port". L'option ApplyImmediately=True
    permet d'appliquer immédiatement la modification.
    """
    try:
        response = rds_client.modify_db_instance(
            DBInstanceIdentifier=db_instance_identifier,
            DBPortNumber=new_port,
            ApplyImmediately=True
        )
        print(f"✅ Modification demandée pour {db_instance_identifier}: DBPortNumber -> {new_port}")
        return True
    except ClientError as e:
        print(f"❌ Erreur lors de la modification de {db_instance_identifier}: {e}")
        return False

def reboot_instance(db_instance_identifier):
    """Redémarre l'instance RDS pour appliquer le changement de port."""
    try:
        rds_client.reboot_db_instance(DBInstanceIdentifier=db_instance_identifier)
        print(f"⏳ Redémarrage de l'instance {db_instance_identifier} en cours...")
        return True
    except ClientError as e:
        print(f"❌ Erreur lors du redémarrage de {db_instance_identifier}: {e}")
        return False

def wait_for_instance(db_instance_identifier, timeout=TIMEOUT, interval=POLL_INTERVAL):
    """Attend que l'instance RDS devienne "available"."""
    elapsed = 0
    while elapsed < timeout:
        try:
            response = rds_client.describe_db_instances(DBInstanceIdentifier=db_instance_identifier)
            status = response["DBInstances"][0]["DBInstanceStatus"]
            print(f"⏳ Instance {db_instance_identifier} en état: {status}")
            if status.lower() == "available":
                return True
        except ClientError as e:
            print(f"❌ Erreur lors de la vérification de l'état de {db_instance_identifier}: {e}")
            return False
        time.sleep(interval)
        elapsed += interval
    print(f"❌ Timeout: L'instance {db_instance_identifier} n'est pas 'available' après {timeout} secondes.")
    return False

def remediate_rds_port():
    """
    Parcourt toutes les instances RDS, identifie celles dont le port est TARGET_OLD_PORT,
    modifie leur configuration pour utiliser TARGET_NEW_PORT, redémarre l'instance, et attend
    qu'elle soit de nouveau "available". Retourne un tableau des résultats.
    """
    results = []
    instances = list_rds_instances()
    for instance in instances:
        identifier = instance["DBInstanceIdentifier"]
        current_port = instance.get("Endpoint", {}).get("Port")
        status = "Compliant"
        updated_port = current_port

        if current_port == TARGET_OLD_PORT:
            print(f"🔍 Instance {identifier} utilise le port {current_port} (à changer).")
            if modify_instance_port(identifier, TARGET_NEW_PORT):
                if reboot_instance(identifier):
                    if wait_for_instance(identifier):
                        new_instance = rds_client.describe_db_instances(DBInstanceIdentifier=identifier)["DBInstances"][0]
                        updated_port = new_instance.get("Endpoint", {}).get("Port")
                        status = "Updated"
                    else:
                        status = "Error: Instance not available"
                else:
                    status = "Error: Reboot failed"
            else:
                status = "Error: Modification failed"
        else:
            print(f"🔍 Instance {identifier} utilise le port {current_port} (conforme).")
        
        results.append([identifier, current_port, updated_port, status])
    return results

def print_results_table(results):
    headers = ["DBInstanceIdentifier", "Port Before", "Port After", "Status"]
    print("\n=== Résultats de la remédiation des ports RDS ===")
    print(tabulate(results, headers=headers, tablefmt="grid"))

def main():
    results = remediate_rds_port()
    print_results_table(results)

if __name__ == "__main__":
    main()
