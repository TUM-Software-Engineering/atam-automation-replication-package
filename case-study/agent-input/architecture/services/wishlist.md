# Wishlist Service

The wishlist service provides the bounded context `Wishlist`.
It is responsible for managing wishlists of users.

## Domain Model

[Diagram source: wishlistDomainModel](../../diagrams/services/wishlistDomainModel.hyl)

> **info:**
>
> Imported entities from other bounded contexts are marked with a dashed border.

## Technology Stack

- **Language**: Rust
- **Framework**: [axum](https://docs.rs/axum/latest/axum/)
- **GraphQL Library**: [async_graphql](https://docs.rs/async-graphql/latest/async_graphql/)
- **Database**: MongoDB

## Events

This section lists events that are defined or used by the wishlist service.

### Subscribed Events

- [user/user/created](user.md#userusercreated): Used to validate that wishlists belong to an existing user
- [catalog/product-variant/created](catalog.md#catalogproduct-variantcreated): Used to validate that product variants contained in wishlists exist
