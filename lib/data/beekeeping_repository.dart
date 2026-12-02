import 'package:apicultor/data/schema.dart';
import 'package:apicultor/domain/beekeeping_models.dart';
import 'package:flutter/foundation.dart';
import 'package:path/path.dart' as path;
import 'package:path_provider/path_provider.dart';
import 'package:powersync/powersync.dart';

/// Offline-first store. Every write goes to local SQLite first; PowerSync
/// queues it for upload once a backend connection exists.
class BeekeepingRepository {
  BeekeepingRepository(this.database);

  final PowerSyncDatabase database;

  static Future<BeekeepingRepository> open() async {
    final String dbPath;
    if (kIsWeb) {
      dbPath = 'apicultor.db';
    } else {
      final directory = await getApplicationSupportDirectory();
      dbPath = path.join(directory.path, 'apicultor.db');
    }
    final database = PowerSyncDatabase(schema: schema, path: dbPath);
    await database.initialize();
    return BeekeepingRepository(database);
  }

  static String _now() => DateTime.now().toUtc().toIso8601String();

  Stream<List<Apiary>> watchApiaries() => database
      .watch('SELECT * FROM apiaries ORDER BY name COLLATE NOCASE')
      .map((rows) => rows.map(Apiary.fromRow).toList());

  Future<List<Apiary>> listApiaries() => watchApiaries().first;

  Future<Apiary> createApiary(String name) async {
    final now = _now();
    final row = await database.execute(
      'INSERT INTO apiaries(id, name, created_at, updated_at) '
      'VALUES (uuid(), ?, ?, ?) RETURNING *',
      [name.trim(), now, now],
    );
    return Apiary.fromRow(row.single);
  }

  static String _hivesQuery(String where) => '''
    SELECT h.id, h.apiary_id, h.code,
      (SELECT i.condition FROM inspections i
         WHERE i.hive_id = h.id ORDER BY i.started_at DESC LIMIT 1)
        AS condition,
      (SELECT i.queen_seen FROM inspections i
         WHERE i.hive_id = h.id ORDER BY i.started_at DESC LIMIT 1)
        AS queen_seen,
      (SELECT count(*) FROM tasks t
         WHERE t.hive_id = h.id AND t.status = 'open')
        AS pending_tasks
    FROM hives h
    WHERE $where
    ORDER BY h.code COLLATE NOCASE
  ''';

  Stream<List<Hive>> watchHives(String apiaryId) => database
      .watch(_hivesQuery('h.apiary_id = ?'), parameters: [apiaryId])
      .map((rows) => rows.map(Hive.fromRow).toList());

  Future<List<Hive>> listHives(String apiaryId) => watchHives(apiaryId).first;

  /// Throws [DuplicateHiveCodeException] if the apiary already has [code].
  Future<Hive> createHive({
    required String apiaryId,
    required String code,
  }) async {
    final trimmed = code.trim();
    final id = await database.writeTransaction((tx) async {
      final existing = await tx.getOptional(
        'SELECT id FROM hives WHERE apiary_id = ? AND code = ? COLLATE NOCASE',
        [apiaryId, trimmed],
      );
      if (existing != null) throw DuplicateHiveCodeException(trimmed);
      final now = _now();
      final row = await tx.execute(
        'INSERT INTO hives(id, apiary_id, code, created_at, updated_at) '
        'VALUES (uuid(), ?, ?, ?, ?) RETURNING id',
        [apiaryId, trimmed, now, now],
      );
      return row.single['id']! as String;
    });
    final row = await database.get(
      _hivesQuery('h.id = ?'),
      [id],
    );
    return Hive.fromRow(row);
  }

  /// Records a finished inspection. Inspections are never overwritten; the
  /// hive's current state is read from the latest one.
  Future<void> finishInspection({
    required Hive hive,
    required DateTime startedAt,
    required DateTime finishedAt,
    HiveCondition? condition,
    bool? queenSeen,
  }) async {
    await database.execute(
      'INSERT INTO inspections'
      '(id, hive_id, started_at, finished_at, condition, queen_seen, created_at) '
      'VALUES (uuid(), ?, ?, ?, ?, ?, ?)',
      [
        hive.id,
        startedAt.toUtc().toIso8601String(),
        finishedAt.toUtc().toIso8601String(),
        condition?.name,
        queenSeen == null ? null : (queenSeen ? 1 : 0),
        _now(),
      ],
    );
  }

  Future<void> close() => database.close();
}
