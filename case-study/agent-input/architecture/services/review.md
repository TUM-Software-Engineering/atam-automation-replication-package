# Review Service

The review service provides the bounded context `Review`.
It is responsible for managing reviews of users.

## Domain Model

[Diagram source: reviewDomainModel](../../diagrams/services/reviewDomainModel.hyl)

> **info:**
>
> Imported entities from other bounded contexts are marked with a dashed border.

## Technology Stack

- **Language**: Rust
- **Framework**: [axum](https://docs.rs/axum/latest/axum/)
- **GraphQL Library**: [async_graphql](https://docs.rs/async-graphql/latest/async_graphql/)
- **Database**: MongoDB

## Events

This section lists events that are defined or used by the review service.

### Subscribed Events

- [user/user/created](user.md#userusercreated): Used to validate that reviews belong to an existing user
- [catalog/product-variant/created](catalog.md#catalogproduct-variantcreated): Used to validate that product variants contained in reviews exist
