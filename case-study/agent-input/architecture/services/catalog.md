# Catalog Service

The catalog service consists of the bounded contexts `Catalog`, `Category`, and `CategoryValue`.
It is responsible for managing products, their variants and versions, categories, and their respective characteristics and values.

## Domain Model

[Diagram source: catalogDomainModel](../../diagrams/services/catalogDomainModel.hyl)

> **info:**
>
> Imported entities from other bounded contexts are marked with a dashed border.

## Technology Stack

- **Language**: Kotlin
- **Framework**: Spring Boot
- **GraphQL Library**: GraphQL Kotlin
- **Database**: PostgreSQL
- **Schema Management**: Flyway

## Events

This section lists events that are defined or used by the catalog service.

### Published Events



#### catalog/product/created


This event is published when a new product is created.

```tsx
{
  id: string,
  internalName: string,
  isPubliclyVisible: boolean,
  defaultVariantId: string,
  categoryIds: string[]
}
```




#### catalog/product-variant/created


This event is published when a new product variant is created.
This includes the default variant created when a product is created.

```tsx
{
  id: string,
  productId: string,
  currentVersionId: string,
  isPubliclyVisible: boolean
}
```




#### catalog/product-variant-version/created


This event is published when a new product variant version is created.
This includes the initial version created when a product variant is created.

```tsx
{
  id: string,
  name: string,
  description: string,
  version: number,
  retailPrice: number,
  createdAt: string,
  canBeReturnedForDays?: number,
  productVariantId: string,
  taxRateId: string,
  weight: number,
  mediaIds: string[]
}
```




#### catalog/category/created


This event is published when a new category is created.

```tsx
{
  id: string,
  name: string,
  description: string
}
```




#### catalog/product/updated


This event is published when a product is updated.

```tsx
{
  id: string,
  internalName: string,
  isPubliclyVisible: boolean,
  defaultVariantId: string,
  categoryIds: string[]
}
```




#### catalog/product-variant/updated


This event is published when a product variant is updated.

```tsx
{
  id: string,
  isPubliclyVisible: boolean
}
```


### Subscribed Events

- [tax/tax-rate/created](tax.md#taxtax-rate-versioncreated): Used to import `TaxRate` from the `Tax` bounded context.
- [media/media/created](media.md#mediamediacreated): Used to import `Media` from the `Media` bounded context.

## Important ADRs

- [Merge Category and Product Service](../adr/3-merge-category-and-product-service.md)
