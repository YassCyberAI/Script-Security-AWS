#!/usr/bin/env python3
"""
===============================================================================
Script: remediate_ec2_imdsv2.py (amélioré avec tableau avant/après)
===============================================================================
Description:
    Ce script remédie au problème "ec2-imdsv2-check-conformance-pack-ulgzm3otk"
    en forçant l'utilisation d'IMDSv2 sur toutes les instances EC2 de la région
    spécifiée. Il affiche un tableau comparatif avant/après pour visualiser
    rapidement les modifications apportées.

Usage:
    1. Configurez vos identifiants AWS.
    2. Installez les dépendances : pip install boto3 tabulate
    3. Exécutez le script : python remediate_ec2_imdsv2.py

Notes:
    - Nécessite des autorisations pour lister et modifier les instances EC2.
===============================================================================
"""

import boto3
from tabulate import tabulate

# =========================
# CONFIGURATION
# =========================
REGION = "us-east-1"  # Spécifiez ici la région AWS à utiliser
# =========================

def get_all_instances(region):
    """
    Récupère et retourne la liste de toutes les instances EC2 dans la région spécifiée.

    Parameters:
        region (str): La région AWS à interroger.

    Returns:
        list: Une liste des instances EC2.
    """
    ec2_client = boto3.client('ec2', region_name=region)
    instances = []
    paginator = ec2_client.get_paginator('describe_instances')
    for page in paginator.paginate():
        for reservation in page.get("Reservations", []):
            for instance in reservation.get("Instances", []):
                instances.append(instance)
    return instances

def update_instance_metadata(instance_id, region):
    """
    Met à jour les options de métadonnées de l'instance spécifiée pour exiger l'utilisation d'IMDSv2.

    Parameters:
        instance_id (str): L'identifiant de l'instance EC2.
        region (str): La région AWS.

    Returns:
        str: Nouveau statut HttpTokens après mise à jour.
    """
    ec2_client = boto3.client('ec2', region_name=region)
    try:
        response = ec2_client.modify_instance_metadata_options(
            InstanceId=instance_id,
            HttpTokens='required'
        )
        print(f"Instance {instance_id} mise à jour avec succès.")
        return 'required'
    except Exception as e:
        print(f"Erreur lors de la mise à jour de l'instance {instance_id}: {e}")
        return 'Erreur'

def remediate_imdsv2(region):
    """
    Parcourt toutes les instances EC2 et met à jour celles non conformes.
    Affiche un tableau avant/après des statuts HttpTokens.
    """
    print(f"Recherche des instances EC2 dans la région {region}...")
    instances = get_all_instances(region)
    print(f"{len(instances)} instance(s) trouvée(s).\n")

    results = []  # Tableau de résultats avant/après

    for instance in instances:
        instance_id = instance.get("InstanceId")
        metadata_options = instance.get("MetadataOptions", {})
        current_tokens = metadata_options.get("HttpTokens", "optional")

        print(f"Vérification de l'instance {instance_id}: HttpTokens = {current_tokens}")
        updated_tokens = current_tokens

        if current_tokens != "required":
            print(f" -> Instance non conforme. Mise à jour en cours...")
            updated_tokens = update_instance_metadata(instance_id, region)
        else:
            print(f" -> Instance déjà conforme.")

        results.append([instance_id, current_tokens, updated_tokens])

    # Affichage du tableau comparatif
    print("\nRécapitulatif des modifications :")
    print(tabulate(results, headers=["Instance ID", "HttpTokens Avant", "HttpTokens Après"], tablefmt="fancy_grid"))

    print("\nFin du script.")

def main():
    remediate_imdsv2(REGION)

if __name__ == '__main__':
    main()
