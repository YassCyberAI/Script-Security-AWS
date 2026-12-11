#!/usr/bin/env python3
r"""
===============================================================================
Script: remediate_ec2_instance_profile_autoscaling.py
===============================================================================
Description:
    Ce script vérifie toutes les instances EC2 dans la région spécifiée et s'assure
    qu'elles ont un instance profile IAM attaché.
    
    Pour chaque instance :
      - Si elle fait partie d'un groupe Auto Scaling (détectée via le tag 
        "aws:autoscaling:groupName"), le script tente de récupérer l'instance profile
        défini dans la configuration de lancement du groupe.
          - Si cet instance profile est trouvé, il est attaché à l'instance.
          - Sinon, le script utilise le profile par défaut en mode "fallback" et affiche
            un message d'avertissement.
      - Pour une instance standalone (non Auto Scaling), le script vérifie (et crée si
        nécessaire) un instance profile par défaut ainsi qu'un rôle associé, puis l'attache.
        
Usage:
    1. Configurez vos identifiants AWS (via "aws configure" ou via les variables d'environnement).
    2. (Optionnel) Créez et activez un environnement virtuel:
         python3 -m venv venv
         source venv/bin/activate       # Sous Linux/Mac
         venv\Scripts\activate          # Sous Windows
    3. Installez boto3 si nécessaire:
         pip install boto3
    4. Exécutez le script:
         python remediate_ec2_instance_profile_autoscaling.py

Configuration:
    - REGION: Région AWS à utiliser (ex: "us-west-2").
    - DEFAULT_INSTANCE_PROFILE_NAME: Nom de l'instance profile par défaut à utiliser pour
      les instances standalone ou en fallback.
    - DEFAULT_INSTANCE_ROLE_NAME: Nom du rôle associé à l'instance profile par défaut.

Notes:
    - Pour les instances gérées par Auto Scaling, il est recommandé de mettre à jour la
      configuration de lancement (launch configuration/launch template) pour que les nouvelles
      instances soient correctement configurées.
    - Ce script nécessite des autorisations suffisantes pour décrire et modifier les instances EC2,
      ainsi que pour créer/associer des rôles et instance profiles IAM.
===============================================================================
"""

import boto3
import json
from botocore.exceptions import ClientError

# =========================
# CONFIGURATION
# =========================
REGION = "us-east-1"  # Région AWS
DEFAULT_INSTANCE_PROFILE_NAME = "DefaultEC2InstanceProfile"  # Instance profile par défaut pour les instances standalone
DEFAULT_INSTANCE_ROLE_NAME = "DefaultEC2InstanceRole"          # Rôle associé par défaut
# =========================

def ensure_default_instance_profile(profile_name, role_name):
    """
    Vérifie si l'instance profile et le rôle associé existent.
    S'ils n'existent pas, ils sont créés, puis le rôle est ajouté à l'instance profile.
    """
    iam_client = boto3.client('iam')
    
    # Vérifier ou créer l'instance profile
    try:
        iam_client.get_instance_profile(InstanceProfileName=profile_name)
        print(f"Instance profile '{profile_name}' existe déjà.")
    except iam_client.exceptions.NoSuchEntityException:
        print(f"Instance profile '{profile_name}' n'existe pas. Création en cours...")
        try:
            iam_client.create_instance_profile(InstanceProfileName=profile_name)
            print(f"Instance profile '{profile_name}' créé avec succès.")
        except Exception as e:
            print(f"Erreur lors de la création de l'instance profile '{profile_name}': {e}")
    
    # Vérifier ou créer le rôle
    try:
        iam_client.get_role(RoleName=role_name)
        print(f"Rôle '{role_name}' existe déjà.")
    except iam_client.exceptions.NoSuchEntityException:
        print(f"Rôle '{role_name}' n'existe pas. Création en cours...")
        trust_policy = {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {"Service": "ec2.amazonaws.com"},
                    "Action": "sts:AssumeRole"
                }
            ]
        }
        try:
            iam_client.create_role(
                RoleName=role_name,
                AssumeRolePolicyDocument=json.dumps(trust_policy),
                Description="Rôle par défaut pour les instances EC2 utilisé par le script de remédiation."
            )
            print(f"Rôle '{role_name}' créé avec succès.")
        except Exception as e:
            print(f"Erreur lors de la création du rôle '{role_name}': {e}")
    
    # Ajouter le rôle à l'instance profile s'il n'est pas déjà associé
    try:
        instance_profile = iam_client.get_instance_profile(InstanceProfileName=profile_name)
        roles = instance_profile.get("InstanceProfile", {}).get("Roles", [])
        if not any(r["RoleName"] == role_name for r in roles):
            iam_client.add_role_to_instance_profile(InstanceProfileName=profile_name, RoleName=role_name)
            print(f"Rôle '{role_name}' ajouté à l'instance profile '{profile_name}'.")
        else:
            print(f"Rôle '{role_name}' est déjà associé à l'instance profile '{profile_name}'.")
    except Exception as e:
        print(f"Erreur lors de l'ajout du rôle '{role_name}' à l'instance profile '{profile_name}': {e}")

def get_all_instances(region):
    """
    Récupère et retourne la liste de toutes les instances EC2 dans la région spécifiée.
    """
    ec2_client = boto3.client('ec2', region_name=region)
    instances = []
    paginator = ec2_client.get_paginator('describe_instances')
    for page in paginator.paginate():
        for reservation in page.get("Reservations", []):
            for instance in reservation.get("Instances", []):
                instances.append(instance)
    return instances

def is_autoscaling_instance(instance):
    """
    Vérifie si l'instance fait partie d'un groupe Auto Scaling via le tag "aws:autoscaling:groupName".
    """
    tags = instance.get("Tags", [])
    for tag in tags:
        if tag.get("Key") == "aws:autoscaling:groupName":
            return True
    return False

def get_autoscaling_instance_profile(instance, region):
    """
    Pour une instance faisant partie d'un groupe Auto Scaling, tente de récupérer l'instance profile défini
    dans la configuration de lancement (launch configuration ou launch template) du groupe.
    
    Returns:
        Le nom de l'instance profile s'il est trouvé, sinon None.
    """
    asg_name = None
    for tag in instance.get("Tags", []):
        if tag.get("Key") == "aws:autoscaling:groupName":
            asg_name = tag.get("Value")
            break
    if not asg_name:
        return None

    asg_client = boto3.client("autoscaling", region_name=region)
    try:
        response = asg_client.describe_auto_scaling_groups(AutoScalingGroupNames=[asg_name])
        groups = response.get("AutoScalingGroups", [])
        if not groups:
            return None
        group = groups[0]
        # Si le groupe utilise une launch configuration
        if "LaunchConfigurationName" in group and group["LaunchConfigurationName"]:
            lc_name = group["LaunchConfigurationName"]
            lc_response = asg_client.describe_launch_configurations(LaunchConfigurationNames=[lc_name])
            lcs = lc_response.get("LaunchConfigurations", [])
            if lcs:
                lc = lcs[0]
                profile = lc.get("IamInstanceProfile", None)
                if profile:
                    print(f"Pour l'ASG '{asg_name}', le launch configuration utilise le profile: {profile}")
                    return profile
        # Si le groupe utilise un launch template
        elif "LaunchTemplate" in group and group["LaunchTemplate"]:
            lt_spec = group["LaunchTemplate"]
            lt_id = lt_spec.get("LaunchTemplateId")
            version = lt_spec.get("Version", "$Latest")
            ec2_client = boto3.client("ec2", region_name=region)
            lt_response = ec2_client.describe_launch_template_versions(LaunchTemplateId=lt_id, Versions=[version])
            versions = lt_response.get("LaunchTemplateVersions", [])
            if versions:
                lt = versions[0]
                ip = lt.get("LaunchTemplateData", {}).get("IamInstanceProfile", {})
                profile_name = ip.get("Name", None)
                if profile_name:
                    print(f"Pour l'ASG '{asg_name}', le launch template utilise le profile: {profile_name}")
                    return profile_name
    except Exception as e:
        print(f"Erreur lors de la récupération de l'instance profile pour l'ASG '{asg_name}': {e}")
        return None
    return None

def attach_instance_profile(instance_id, region, instance_profile_name):
    """
    Associe l'instance profile spécifié à l'instance.
    """
    ec2_client = boto3.client('ec2', region_name=region)
    try:
        response = ec2_client.associate_iam_instance_profile(
            InstanceId=instance_id,
            IamInstanceProfile={'Name': instance_profile_name}
        )
        association_id = response.get("IamInstanceProfileAssociation", {}).get("AssociationId", "Inconnu")
        print(f"Instance {instance_id} mise à jour. Association créée (AssociationId: {association_id}).")
    except Exception as e:
        print(f"Erreur lors de l'association de l'instance profile pour l'instance {instance_id}: {e}")

def remediate_instance_profiles(region, default_profile_name, default_role_name):
    """
    Parcourt toutes les instances EC2 dans la région spécifiée et, pour celles qui n'ont pas
    d'instance profile attaché, agit comme suit :
      - Pour une instance appartenant à un groupe Auto Scaling, tente de récupérer l'instance profile
        défini dans la configuration de lancement de l'ASG.
          - Si trouvé, il l'attache.
          - Sinon, il utilise le profil par défaut en fallback.
      - Pour une instance standalone, il attache directement le profil par défaut.
    """
    print(f"Recherche des instances EC2 dans la région {region}...")
    instances = get_all_instances(region)
    print(f"{len(instances)} instance(s) trouvée(s).")
    
    # Vérifier ou créer l'instance profile par défaut et le rôle associé
    ensure_default_instance_profile(default_profile_name, default_role_name)
    
    for instance in instances:
        instance_id = instance.get("InstanceId")
        if "IamInstanceProfile" in instance:
            print(f"Instance {instance_id} a déjà un instance profile attaché.")
            continue
        
        if is_autoscaling_instance(instance):
            print(f"Instance {instance_id} est lancée par Auto Scaling.")
            asg_profile = get_autoscaling_instance_profile(instance, region)
            if asg_profile:
                print(f"Récupération de l'instance profile de l'ASG: {asg_profile} pour l'instance {instance_id}.")
                attach_instance_profile(instance_id, region, asg_profile)
            else:
                print(f"Impossible de récupérer un instance profile pour l'instance {instance_id} dans l'ASG.")
                print(f"Utilisation du profile par défaut '{default_profile_name}' en fallback pour l'instance {instance_id}.")
                attach_instance_profile(instance_id, region, default_profile_name)
        else:
            print(f"Instance {instance_id} n'a pas d'instance profile attaché. Association du profile par défaut '{default_profile_name}'...")
            attach_instance_profile(instance_id, region, default_profile_name)

def main():
    remediate_instance_profiles(REGION, DEFAULT_INSTANCE_PROFILE_NAME, DEFAULT_INSTANCE_ROLE_NAME)

if __name__ == '__main__':
    main()
