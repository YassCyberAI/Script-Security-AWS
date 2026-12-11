#!/usr/bin/env python3
"""
===============================================================================
Script: remediate_alb_drop_invalid_headers.py
===============================================================================
Description:
    Ce script vérifie que chaque Application Load Balancer (ALB) dans la région 
    spécifiée a l'attribut 'routing.http.drop_invalid_header_fields.enabled'
    configuré sur "true". Si un ALB ne respecte pas cette configuration,
    le script met à jour l'attribut afin de le définir sur "true".
    
    Un tableau récapitulatif est affiché montrant le nom de l'ALB, la valeur 
    avant mise à jour, la valeur après mise à jour et le statut de conformité.
    
Usage:
    Configurez vos identifiants AWS et exécutez le script :
        python remediate_alb_drop_invalid_headers.py
===============================================================================
"""

import boto3
from botocore.exceptions import ClientError
from tabulate import tabulate

# =========================
# CONFIGURATION
# =========================
REGION = "us-east-1"
TARGET_ATTRIBUTE_KEY = "routing.http.drop_invalid_header_fields.enabled"
REQUIRED_VALUE = "true"
# =========================

elbv2_client = boto3.client("elbv2", region_name=REGION)

def list_albs():
    """Liste tous les ALB (Application Load Balancers) dans la région spécifiée."""
    try:
        response = elbv2_client.describe_load_balancers()
        # Filtrer uniquement les ALB (type = "application")
        albs = [lb for lb in response.get("LoadBalancers", []) if lb.get("Type") == "application"]
        return albs
    except ClientError as e:
        print(f"❌ Erreur lors de la récupération des ALB: {e}")
        return []

def get_alb_attribute(lb_arn, attribute_key):
    """Retourne la valeur de l'attribut spécifié pour un ALB donné."""
    try:
        response = elbv2_client.describe_load_balancer_attributes(LoadBalancerArn=lb_arn)
        attributes = response.get("Attributes", [])
        for attr in attributes:
            if attr.get("Key") == attribute_key:
                return attr.get("Value")
        return None
    except ClientError as e:
        print(f"❌ Erreur lors de la récupération des attributs pour {lb_arn}: {e}")
        return None

def update_alb_attribute(lb_arn, attribute_key, value):
    """Met à jour l'attribut spécifié pour un ALB avec la valeur donnée."""
    try:
        elbv2_client.modify_load_balancer_attributes(
            LoadBalancerArn=lb_arn,
            Attributes=[{"Key": attribute_key, "Value": value}]
        )
        return True
    except ClientError as e:
        print(f"❌ Erreur lors de la mise à jour de l'attribut pour {lb_arn}: {e}")
        return False

def remediate_albs():
    """Vérifie et met à jour l'attribut de chaque ALB pour s'assurer qu'il est conforme."""
    results = []
    albs = list_albs()
    for alb in albs:
        lb_arn = alb.get("LoadBalancerArn")
        lb_name = alb.get("LoadBalancerName")
        current_value = get_alb_attribute(lb_arn, TARGET_ATTRIBUTE_KEY)
        status = "Compliant"
        new_value = current_value
        if current_value != REQUIRED_VALUE:
            if update_alb_attribute(lb_arn, TARGET_ATTRIBUTE_KEY, REQUIRED_VALUE):
                new_value = REQUIRED_VALUE
                status = "Updated"
            else:
                status = "Error"
        results.append([lb_name, current_value, new_value, status])
    return results

def main():
    results = remediate_albs()
    headers = ["ALB Name", "Value Before", "Value After", "Status"]
    print("\n=== ALB 'Drop Invalid Header Fields' Remediation Results ===")
    print(tabulate(results, headers=headers, tablefmt="grid"))

if __name__ == "__main__":
    main()
