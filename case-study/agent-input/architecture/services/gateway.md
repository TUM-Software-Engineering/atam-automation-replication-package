# Gateway

The gateway is the entry point for the MiSArch system.
It is responsible for routing requests to the correct service and handling authentication.
Requests are forwarded via dapr service invocation to the respective service.

## Technology Stack

- **Language**: TypeScript
- **Framework**: GraphQL Mesh

## Important ADRs

- [Use GraphQL API Gateway](../adr/2-use-graphql-api-gateway.md)
