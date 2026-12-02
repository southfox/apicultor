import 'package:powersync/powersync.dart';

/// Local SQLite schema shared by Android, iOS and web.
///
/// PowerSync adds a text `id` column (UUID) to every table. Tables are views,
/// so SQL constraints (UNIQUE, FOREIGN KEY) live in Postgres, not here.
/// `owner_id` stays null for rows created before the first sign-in; the
/// server fills it from the authenticated user when the row is uploaded.
const schema = Schema([
  Table('apiaries', [
    Column.text('owner_id'),
    Column.text('name'),
    Column.text('created_at'),
    Column.text('updated_at'),
  ]),
  Table(
    'hives',
    [
      Column.text('owner_id'),
      Column.text('apiary_id'),
      Column.text('code'),
      Column.text('created_at'),
      Column.text('updated_at'),
    ],
    indexes: [
      Index('apiary', [IndexedColumn('apiary_id')]),
    ],
  ),
  Table(
    'inspections',
    [
      Column.text('owner_id'),
      Column.text('hive_id'),
      Column.text('started_at'),
      Column.text('finished_at'),
      Column.text('condition'),
      Column.integer('queen_seen'),
      Column.text('created_at'),
    ],
    indexes: [
      Index('hive_started', [
        IndexedColumn('hive_id'),
        IndexedColumn('started_at'),
      ]),
    ],
  ),
  Table(
    'tasks',
    [
      Column.text('owner_id'),
      Column.text('hive_id'),
      Column.text('description'),
      Column.text('status'),
      Column.text('due_on'),
      Column.text('created_at'),
      Column.text('updated_at'),
    ],
    indexes: [
      Index('hive_status', [
        IndexedColumn('hive_id'),
        IndexedColumn('status'),
      ]),
    ],
  ),
]);
