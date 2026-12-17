# k7y6jahw Helm Chart

Two-tier web application containing the Nginx frontend, Python Flask backend, load generator, ConfigMaps, Services, and HPA.

## Usage

- Lint: `helm lint ./helm/webapp`
- Template: `helm template webapp ./helm/webapp --namespace k7y6ja`
- Install / Upgrade: `helm upgrade --install webapp ./helm/webapp --namespace k7y6ja --create-namespace`
- Uninstall: `helm uninstall webapp -n k7y6ja`
