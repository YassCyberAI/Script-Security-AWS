#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
===============================================================================
 Script : Fix_EIP_Attachment.py
===============================================================================
 Objectif :
   - Vérifier toutes les EIPs dans une région donnée.
   - Détecter celles qui ne sont pas attachées (AssociationId = null).
   - Tenter de les associer à une instance EC2 running (si disponible).
   - Afficher l'état avant / après l'opération.

 Règle concernée : "eip-attached-conformance-pack-3ykzk6uaw"

 Usage :
   1) pip install boto3 tabulate
   2) aws configure
   3) python Fix_EIP_Attachment.py

 Auteur : AWS Security Automation
===============================================================================
"""

import boto3
from botocore.exceptions import ClientError
from tabulate import tabulate

REGION = "us-east-1"
ec2_client = boto3.client("ec2", region_name=REGION)

def get_all_eips():
    """
    Récupère et renvoie la liste de toutes les EIPs (adresses élastiques) pour la région.
    """
    try:
        response = ec2_client.describe_addresses()
        return response.get('Addresses', [])
    except ClientError as e:
        print(f"❌ Erreur lors de la récupération des EIPs : {e}")
        return []

def get_running_instance_id():
    """
    Renvoie l'ID de la première instance EC2 'running' trouvée, ou None si aucune.
    (Vous pouvez ajuster la logique de sélection ici si nécessaire.)
    """
    try:
        response = ec2_client.describe_instances(Filters=[{'Name': 'instance-state-name', 'Values': ['running']}])
        reservations = response.get("Reservations", [])
        if not reservations:
            return None
        
        # On prend la première instance "running" trouvée
        first_instance = reservations[0]['Instances'][0]
        return first_instance['InstanceId']
    except ClientError as e:
        print(f"❌ Erreur lors de la récupération des instances : {e}")
        return None

def associate_eip(allocation_id, instance_id):
    """
    Associe une EIP (à partir de son AllocationId) à une instance EC2 running.
    """
    try:
        response = ec2_client.associate_address(
            AllocationId=allocation_id,
            InstanceId=instance_id
        )
        return response
    except ClientError as e:
        print(f"❌ Erreur lors de l'association de l'EIP {allocation_id} à l'instance {instance_id} : {e}")
        return None

def display_eip_table(eips, title=""):
    """
    Affiche un tableau récapitulatif des EIPs (Public IP, Allocation ID, Instance ID, Association ID).
    """
    table_data = []
    for eip in eips:
        public_ip = eip.get('PublicIp')
        allocation_id = eip.get('AllocationId')
        instance_id = eip.get('InstanceId', "None")
        assoc_id = eip.get('AssociationId', "None")
        table_data.append([public_ip, allocation_id, instance_id, assoc_id])
    
    print(title)
    print(tabulate(table_data, headers=["PublicIp", "AllocationId", "InstanceId", "AssociationId"], tablefmt="grid"))
    print()

def main():
    print("\n=== Vérification et Fix des EIPs (eip-attached-conformance-pack-3ykzk6uaw) ===\n")

    # 1. Récupération de toutes les EIPs
    all_eips = get_all_eips()

    # 2. Affichage de l'état initial
    print("🔍 État initial des EIPs :")
    display_eip_table(all_eips, title="--- TABLEAU DES EIPs (AVANT) ---")

    # 3. Vérification et tentative de correction (association)
    #    pour chaque EIP sans AssociationId
    instance_id_for_fix = get_running_instance_id()
    if not instance_id_for_fix:
        print("⚠️  Aucune instance running disponible pour l'association. "
              "Impossible de corriger automatiquement.")
    else:
        for eip in all_eips:
            if not eip.get('AssociationId'):
                # EIP non attachée => on associe à la première instance running trouvée
                allocation_id = eip.get('AllocationId')
                print(f"🚀 Association de l'EIP {allocation_id} à l'instance {instance_id_for_fix}...")
                associate_eip(allocation_id, instance_id_for_fix)

    # 4. Récupération et affichage final
    all_eips_after = get_all_eips()
    print("🔍 État final des EIPs :")
    display_eip_table(all_eips_after, title="--- TABLEAU DES EIPs (APRÈS) ---")

    print("🎉 Fin de l'opération.\n")

if __name__ == "__main__":
    main()
