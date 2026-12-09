#!/usr/local/bin/python3
import os
import logging
from kubernetes import client, config
from smart_open import open
from datetime import datetime

now = datetime.now()
rnow = now.strftime("%Y%m%d_%H%M%S")
logger = logging.getLogger("Ingestion API")
logger.root.handlers = []
logger.info(f"Testset run ID is {rnow}")

logging.basicConfig(
    format='%(asctime)s %(levelname)-8s %(message)s',
    level=logging.INFO,
    datefmt='%Y-%m-%d %H:%M:%S')


def get_pod_logs(namespace, pod_name_prefix=None, label_selector=None):
    # Load Kubernetes configuration (assumes in-cluster configuration)
    config.load_incluster_config()
    v1 = client.CoreV1Api()
    try:
        pods = v1.list_namespaced_pod(namespace=namespace,label_selector=label_selector)
        # Find the pod name that matches the prefix (if provided)
        pod_name = None
        for pod in pods.items:
            if pod_name_prefix is None or pod.metadata.name.startswith(pod_name_prefix):
                pod_name = pod.metadata.name
                break

            if not pod_name:
                logger.info(f"No pod found with label '{label_selector}' and prefix '{pod_name_prefix}' in namespace '{namespace}'")
                return
            
        logs = v1.read_namespaced_pod_log(name=pod_name,namespace=namespace,container=None,tail_lines=5000)
        return logs

    except client.rest.ApiException as e:
        logger.error(f"Error fetching logs: {e}")



aws_region= os.environ.get('AWS_DEFAULT_REGION','DEAFULT_REGION')
S3_BUC = 'quasar-datalake-evns-s3-2-1213bbfd7024'
INGRESS_DOMAIN = os.environ.get('INGESTION_API_ENDPOINT','API_ENDPOINT')
TEST_DATA_FOLDER='test/artifact/df/cls/'
temp_eks_loc = '/tmp/temp_cgm_onboarded_files/'
test_case_id = os.environ.get('TESTCASEID','123')
functionname = os.environ.get('FUNCTIONNAME','NA')
sleeptime = os.environ.get('SLEEPTIME','10')
testset_run_id = os.environ.get('TESTSETRUNID','DEFAULT_TESTRUN')
testset_run_wf = os.environ.get('WORKFLOW_NAME','12')
rnow = os.environ.get('INGESTTESTTIME','234')

if __name__ == "__main__":
    get_pod_logs(namespace="auth",
                 pod_name_prefix=None,
                 label_selector="app=everest-rls-cls-service")