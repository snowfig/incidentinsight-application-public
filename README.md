# IncidentInsight Application
IncidentInsight is an application for reporting incidents. Users can upload a
file with a description, view reports, and download them. Please keep in mind only files smaller than 5 mb can be uploaded and reported.

Project folders:
web/ – the Flask website
api/ – the API that handles reports
tests/ – the application tests

The website connects to the API using the API_BASE_URL setting. In Azure, the
API runs on a virtual machine and stores reports in Azure Blob Storage. It uses
the VM's managed identity to access the storage container.

Running the tests:
Install the dependencies and run the tests:

python -m pip install -r api/requirements.txt pytest httpx
python -m pytest -q


Deployment:
When changes are pushed to main, GitHub Actions runs the tests. If they pass,
the website is deployed to Azure App Service.

The API is deployed separately to a Linux virtual machine using Ansible.

Infrastructure repository:
The infrastructure repository contains the Terraform and Ansible files, along
with workflows for checking the infrastructure. It links to this application
repository using a Git submodule.

## Workflow examples

The workflow files are in `examples/workflows`. They are examples and do not run automatically in this public copy.
