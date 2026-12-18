# Leonith website

Next.js site for Leonith large-format porcelain slabs, with an admin panel at `/admin` for
products (and their collections), projects and contact-form enquiries.

## What the admin panel manages

| Area | Where it shows on the site |
| --- | --- |
| **Products**: name, collection, finish, size, thickness, uses, photo, shown/hidden | `/collection` grid and filters, `/collection/<name>` pages |
| **Collections**: pick one or type a new name in a product's Collection field; one with no products left is removed automatically | The Collection filter |
| **Projects**: details, brief paragraphs, cover photo, gallery (reorder/remove), order, shown/hidden | `/projects`, `/projects/<name>`, first four on `/about` |
| **Enquiries**: every contact-form message, New/Read/Archived, CSV export | Saved from `/contact`; each one is also emailed to `ENQUIRY_EMAIL_TO` |

The 3D showroom keeps its own fixed slab list (`app/components/slabs.ts`).

## Local development

You need Node 20.12+ and MySQL 8.

```bash
cp .env.example .env.local          # then fill it in (see the comments in the file)
npm install
npm run db:migrate                  # creates the tables
npm run db:seed                     # copies the current products and projects into the database
npm run dev
```

Make the admin password hash for `.env.local` with:

```bash
npm run hash-password -- "a long password"
```

Then open http://localhost:3000/admin.

Changing the database structure: edit `lib/db/schema.ts`, run `npm run db:generate` to write a
migration into `drizzle/`, commit it, and run `npm run db:migrate`.

## Deploying on Hostinger (Node.js app + MySQL)

1. **Database:** in hPanel → Databases, create a MySQL database and user. Note the host, name,
   user and password.
2. **Uploads folder:** create a folder outside the app, e.g. `/home/<user>/leonith-uploads`.
   Uploaded photos live there, so redeploying the app never deletes them. Include it in backups.
3. **Environment variables:** in the Node.js app settings, add everything listed in
   `.env.example`:
   - `DATABASE_URL`, `UPLOAD_DIR`
   - `ADMIN_EMAIL`, `ADMIN_PASSWORD_HASH`, `SESSION_SECRET`
   - `ENQUIRY_EMAIL_TO`, `SITE_URL`
   - SMTP: `smtp.hostinger.com`, port `465`, and the mailbox's address and password.
4. **First deploy:** run these once from the app folder:
   ```bash
   npm ci
   npm run db:migrate
   npm run db:seed
   ```
   With `DATABASE_URL` set, the build prerenders products and projects from the database, so it
   must be able to reach MySQL and the tables must exist. Without it the build still passes, but
   `/collection`, `/projects`, `/about` and `/admin` show errors until it is set.
   Then build and start:
   ```bash
   npm run build
   npm start
   ```
5. **Later deploys:** `npm ci`, `npm run db:migrate` (only does anything when there are new
   migrations), `npm run build`, then restart the app.

## Where things are

- `lib/db/`: database tables (Drizzle ORM) and connection
- `lib/data.ts`: cached reads for the public pages; admin changes refresh them instantly
- `lib/auth.ts`, `lib/session.ts`, `proxy.ts`: admin login (one shared account, signed cookie)
- `lib/uploads.ts`, `app/uploads/[...path]/route.ts`: saving and serving uploaded photos
- `app/admin/`: the admin panel
- `app/contact/actions.ts`, `lib/mail.ts`: saving enquiries and the alert email
