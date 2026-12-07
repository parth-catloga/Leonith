import { relations } from "drizzle-orm";
import { boolean, int, json, mysqlEnum, mysqlTable, text, timestamp, varchar } from "drizzle-orm/mysql-core";

const timestamps = {
  createdAt: timestamp("created_at").notNull().defaultNow(),
  updatedAt: timestamp("updated_at").notNull().defaultNow().onUpdateNow(),
};

// Product collections (Marble, Onyx, ...). Created from the admin panel, including straight
// from the product form. The table's collation is case-insensitive, so "marble" = "Marble".
export const collections = mysqlTable("collections", {
  id: int("id").autoincrement().primaryKey(),
  name: varchar("name", { length: 80 }).notNull().unique(),
  slug: varchar("slug", { length: 100 }).notNull().unique(),
  sortOrder: int("sort_order").notNull().default(0),
  ...timestamps,
});

export const products = mysqlTable("products", {
  id: int("id").autoincrement().primaryKey(),
  slug: varchar("slug", { length: 120 }).notNull().unique(),
  name: varchar("name", { length: 120 }).notNull(),
  collectionId: int("collection_id")
    .notNull()
    .references(() => collections.id, { onDelete: "restrict" }),
  finish: varchar("finish", { length: 120 }).notNull(),
  size: varchar("size", { length: 120 }).notNull(),
  thickness: varchar("thickness", { length: 40 }).notNull(),
  uses: varchar("uses", { length: 255 }).notNull().default(""),
  // A path such as "/uploads/products/abc.webp" or a file in /public such as "/textures/nero.webp".
  image: varchar("image", { length: 255 }).notNull(),
  sortOrder: int("sort_order").notNull().default(0),
  published: boolean("published").notNull().default(true),
  ...timestamps,
});

import { projectTypes } from "../projectTypes";
export { projectTypes };

export const projects = mysqlTable("projects", {
  id: int("id").autoincrement().primaryKey(),
  slug: varchar("slug", { length: 120 }).notNull().unique(),
  name: varchar("name", { length: 120 }).notNull(),
  type: mysqlEnum("type", projectTypes).notNull(),
  // One line, used in lists and as the page description.
  text: varchar("text", { length: 300 }).notNull(),
  location: varchar("location", { length: 120 }).notNull().default(""),
  year: varchar("year", { length: 10 }).notNull().default(""),
  applications: varchar("applications", { length: 255 }).notNull().default(""),
  slab: varchar("slab", { length: 255 }).notNull().default(""),
  brief: json("brief").$type<string[]>().notNull(),
  coverImage: varchar("cover_image", { length: 255 }).notNull(),
  gallery: json("gallery").$type<string[]>().notNull(),
  sortOrder: int("sort_order").notNull().default(0),
  published: boolean("published").notNull().default(true),
  ...timestamps,
});

export const enquiryStatuses = ["new", "read", "archived"] as const;

export const enquiries = mysqlTable("enquiries", {
  id: int("id").autoincrement().primaryKey(),
  name: varchar("name", { length: 120 }).notNull(),
  company: varchar("company", { length: 160 }).notNull().default(""),
  email: varchar("email", { length: 200 }).notNull(),
  phone: varchar("phone", { length: 40 }).notNull().default(""),
  message: text("message").notNull(),
  // Where it came from, e.g. the showroom tile that pre-filled the message.
  source: varchar("source", { length: 200 }).notNull().default(""),
  status: mysqlEnum("status", enquiryStatuses).notNull().default("new"),
  createdAt: timestamp("created_at").notNull().defaultNow(),
});

export const collectionsRelations = relations(collections, ({ many }) => ({ products: many(products) }));
export const productsRelations = relations(products, ({ one }) => ({
  collection: one(collections, { fields: [products.collectionId], references: [collections.id] }),
}));

export type CollectionRow = typeof collections.$inferSelect;
export type ProductRow = typeof products.$inferSelect;
export type ProjectRow = typeof projects.$inferSelect;
export type EnquiryRow = typeof enquiries.$inferSelect;
