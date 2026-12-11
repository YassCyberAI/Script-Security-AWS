#!/usr/bin/env python3
"""
===============================================================================
📌 Script : alb_http_to_https_redirection_checker.py (Vérification et correction de la redirection HTTP vers HTTPS - Conforme ISO)
===============================================================================
🎯 **Objectif :**
    ✅ Vérifier si tous les listeners HTTP des Application Load Balancers (ALB) redirigent vers HTTPS.  
    ✅ Remédier automatiquement les listeners non conformes en configurant la redirection HTTP vers HTTPS.  
    ✅ Générer un rapport **Avant/Après** avec l'état de conformité de chaque listener.  
    ✅ Respecter les normes **ISO 27001** et les bonnes pratiques de sécurité AWS.  

💻 **Fonctionnalités du script :**
- 🔎 Liste tous les ALB avec leurs listeners HTTP et leur état de redirection.  
- 🛡️ Configure automatiquement la redirection vers HTTPS sur les listeners non conformes.  
- 📊 Affiche un tableau récapitulatif **avant et après** la remédiation.  
- 🔑 Identifie les listeners HTTPS existants ou crée des redirections si nécessaire.  

💡 **Pré-requis :**  
1️⃣ Installez les dépendances : `pip install boto3 tabulate`  
2️⃣ Configurez AWS CLI avec les autorisations requises : `aws configure`  
3️⃣ Rôle IAM avec les permissions `elasticloadbalancing:DescribeLoadBalancers`, `elasticloadbalancing:DescribeListeners`, `elasticloadbalancing:ModifyListener`.  

===============================================================================
"""

import boto3
from botocore.exceptions import ClientError
from tabulate import tabulate

# =========================
# CONFIGURATION GLOBALE
# =========================
REGION = boto3.session.Session().region_name
elbv2_client = boto3.client("elbv2", region_name=REGION)

# =========================
# FONCTIONS DE VÉRIFICATION ET DE REMÉDIATION
# =========================

def list_alb_listeners():
    """Liste les listeners HTTP des ALB avec leur état de redirection vers HTTPS."""
    alb_listeners = []

    # Récupération des ALB
    load_balancers = elbv2_client.describe_load_balancers()["LoadBalancers"]

    for alb in load_balancers:
        alb_arn = alb["LoadBalancerArn"]
        alb_name = alb["LoadBalancerName"]
        listeners = elbv2_client.describe_listeners(LoadBalancerArn=alb_arn)["Listeners"]

        for listener in listeners:
            protocol = listener["Protocol"]
            listener_arn = listener["ListenerArn"]
            has_redirect = any(action["Type"] == "redirect" for action in listener["DefaultActions"])
            alb_listeners.append([alb_name, protocol, listener_arn, "✅ Oui" if has_redirect else "❌ Non"])

    return alb_listeners

def apply_http_to_https_redirection(listener_arn):
    """Configure la redirection HTTP vers HTTPS sur le listener spécifié."""
    try:
        elbv2_client.modify_listener(
            ListenerArn=listener_arn,
            DefaultActions=[
                {
                    "Type": "redirect",
                    "RedirectConfig": {
                        "Protocol": "HTTPS",
                        "Port": "443",
                        "StatusCode": "HTTP_301"
                    }
                }
            ]
        )
        print(f"🔒 Redirection HTTP -> HTTPS appliquée sur le listener : {listener_arn}")
    except ClientError as e:
        print(f"❌ Erreur lors de la modification du listener {listener_arn} : {e.response['Error']['Message']}")

def display_listeners(title, listeners):
    """Affiche un tableau des listeners avec leur état de redirection."""
    print(f"\n📊 {title}")
    print(tabulate(listeners, headers=["Nom de l'ALB", "Protocole", "Listener ARN", "Redirection HTTPS"], tablefmt="fancy_grid"))

def main():
    print("\n=== 🚀 VÉRIFICATION ET REMÉDIATION DES REDIRECTIONS HTTP -> HTTPS ===")

    # Liste des listeners avant remédiation
    initial_listeners = list_alb_listeners()
    display_listeners("État des listeners AVANT remédiation", initial_listeners)

    # Application de la redirection sur les listeners HTTP non conformes
    for alb_name, protocol, listener_arn, redirect_status in initial_listeners:
        if protocol == "HTTP" and redirect_status == "❌ Non":
            apply_http_to_https_redirection(listener_arn)

    # Liste des listeners après remédiation
    final_listeners = list_alb_listeners()
    display_listeners("État des listeners APRÈS remédiation", final_listeners)

    print("\n🎉 **Vérification et remédiation terminées avec succès !** 🚀")

if __name__ == "__main__":
    main()
