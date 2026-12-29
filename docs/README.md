# Keepwarm documentation

Organised along the [Diátaxis](https://diataxis.fr/) framework: tutorials to learn, how-to guides
to get something done, reference to look things up, and explanation to understand why.

## Tutorials

- [Quick start](../README.md#quick-start): run Keepwarm with Docker or locally and sign in with a
  demo account.
- A first tour, using the demo: open **Today** as `daniel@brightline.example`, open the overdue
  next step on *Clinic wayfinding signage*, press **Done…** and schedule the next one, log a call,
  then mark the deal won. Open **Pipeline** and move *Warehouse safety signage* to Proposal.

## How-to guides

- [Configure the app](../README.md#configuration) with environment variables.
- [Deploy with Docker Compose](../README.md#deployment) behind HTTPS.
- [Change the database schema](DATABASE.md#migrations) with an Alembic migration.
- [Regenerate the OpenAPI document](API.md) after changing an endpoint (`make openapi`).
- [Run the test suites](../README.md#testing), including the Playwright journeys.
- [Contribute a change](../CONTRIBUTING.md).
- [Publish this repository to GitHub](../PUSHING.md).

## Reference

- [API reference](API.md) and the [OpenAPI document](openapi.yaml)
- [Database: tables, constraints, indexes, locking, migrations](DATABASE.md)
- [Configuration variables](../README.md#configuration) and [scripts](../README.md#scripts)
- [Changelog](../CHANGELOG.md)

## Explanation

- [Architecture](ARCHITECTURE.md): goals, C4 context/containers/components, frontend structure,
  key flows, data flow, cross-cutting concerns, deployment, known limitations
- [Architecture decision records](adr/README.md)
- [Diagrams](diagrams/): Mermaid sources with rendered SVGs
