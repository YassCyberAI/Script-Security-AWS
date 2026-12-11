#!/usr/bin/env python3
import boto3
from botocore.exceptions import ClientError
from tabulate import tabulate

# Configuration
REGION = "us-east-1"
KMS_ALIAS = "alias/s3-default-kms-key"

# Initialisation des clients
s3_client = boto3.client('s3', region_name=REGION)
kms_client = boto3.client('kms', region_name=REGION)

def get_or_create_kms_key(alias_name):
    """Récupère la clé KMS existante ou la crée si elle n'existe pas."""
    try:
        response = kms_client.describe_key(KeyId=alias_name)
        key_id = response['KeyMetadata']['KeyId']
        print(f"✅ Clé KMS existante trouvée : {key_id}")
        return key_id
    except kms_client.exceptions.NotFoundException:
        print("🔑 Aucune clé KMS trouvée. Création en cours...")
        response = kms_client.create_key(Description="KMS key for S3 encryption")
        key_id = response['KeyMetadata']['KeyId']
        kms_client.create_alias(AliasName=alias_name, TargetKeyId=key_id)
        print(f"✅ Nouvelle clé KMS créée et alias assigné : {key_id}")
        return key_id

def get_bucket_encryption(bucket_name):
    """Récupère la configuration de chiffrement du bucket."""
    try:
        response = s3_client.get_bucket_encryption(Bucket=bucket_name)
        rules = response['ServerSideEncryptionConfiguration']['Rules']
        for rule in rules:
            algo = rule['ApplyServerSideEncryptionByDefault']['SSEAlgorithm']
            kms_key_id = rule['ApplyServerSideEncryptionByDefault'].get('KMSMasterKeyID', "Non spécifié")
            return f"{algo} ({kms_key_id})" if algo == "aws:kms" else algo
    except ClientError as e:
        if e.response['Error']['Code'] == 'ServerSideEncryptionConfigurationNotFoundError':
            return "Non chiffré"
        else:
            print(f"❌ Erreur pour {bucket_name}: {e}")
            return "Erreur"

def apply_bucket_encryption(bucket_name, kms_key_id):
    """Applique le chiffrement KMS au bucket."""
    try:
        s3_client.put_bucket_encryption(
            Bucket=bucket_name,
            ServerSideEncryptionConfiguration={
                'Rules': [{
                    'ApplyServerSideEncryptionByDefault': {
                        'SSEAlgorithm': 'aws:kms',
                        'KMSMasterKeyID': kms_key_id
                    }
                }]
            }
        )
        print(f"✅ Chiffrement appliqué sur {bucket_name} avec la clé {kms_key_id}")
    except ClientError as e:
        print(f"❌ Erreur sur {bucket_name}: {e}")

def main():
    kms_key_id = get_or_create_kms_key(KMS_ALIAS)
    buckets = s3_client.list_buckets()['Buckets']
    before_after_table = []

    for bucket in buckets:
        bucket_name = bucket['Name']
        encryption_before = get_bucket_encryption(bucket_name)

        if encryption_before == "Non chiffré":
            apply_bucket_encryption(bucket_name, kms_key_id)
            encryption_after = get_bucket_encryption(bucket_name)
        else:
            encryption_after = encryption_before

        before_after_table.append([bucket_name, encryption_before, encryption_after])

    print("\n=== 🔒 État de chiffrement des buckets (Avant / Après) ===")
    headers = ["Nom du Bucket", "Chiffrement Avant", "Chiffrement Après"]
    print(tabulate(before_after_table, headers=headers, tablefmt="fancy_grid"))

if __name__ == "__main__":
    main()
