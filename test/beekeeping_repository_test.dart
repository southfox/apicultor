// Host setup: `brew install sqlite` and run tool/fetch_powersync_core.sh.
import 'dart:io';

import 'package:apicultor/data/beekeeping_repository.dart';
import 'package:apicultor/domain/beekeeping_models.dart';
import 'package:flutter_test/flutter_test.dart';

import 'support/test_database.dart';

void main() {
  late Directory tempDir;
  late BeekeepingRepository repository;

  setUp(() async {
    tempDir = await Directory.systemTemp.createTemp('apicultor_test');
    repository = BeekeepingRepository(await openTestDatabase(tempDir));
  });

  tearDown(() async {
    await repository.close();
    await tempDir.delete(recursive: true);
  });

  final uuidPattern = RegExp(
    r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
  );

  test('guarda apiarios y colmenas con UUID', () async {
    final apiary = await repository.createApiary('  La Quebrada ');
    final hive = await repository.createHive(apiaryId: apiary.id, code: '1');

    expect(apiary.id, matches(uuidPattern));
    expect(hive.id, matches(uuidPattern));
    expect((await repository.listApiaries()).single.name, 'La Quebrada');
    final hives = await repository.listHives(apiary.id);
    expect(hives.single.code, '1');
    expect(hives.single.condition, isNull);
    expect(hives.single.queenSeen, isNull);
    expect(hives.single.pendingTasks, 0);
  });

  test('rechaza un código de colmena repetido en el mismo apiario', () async {
    final apiary = await repository.createApiary('Norte');
    final other = await repository.createApiary('Sur');
    await repository.createHive(apiaryId: apiary.id, code: 'A1');

    expect(
      repository.createHive(apiaryId: apiary.id, code: 'a1'),
      throwsA(isA<DuplicateHiveCodeException>()),
    );
    await repository.createHive(apiaryId: other.id, code: 'A1');
    expect(await repository.listHives(other.id), hasLength(1));
  });

  test('el estado de la colmena sale de la última inspección', () async {
    final apiary = await repository.createApiary('La Quebrada');
    final hive = await repository.createHive(apiaryId: apiary.id, code: '1');
    final morning = DateTime(2026, 8, 31, 10);

    await repository.finishInspection(
      hive: hive,
      startedAt: morning.add(const Duration(days: 7)),
      finishedAt: morning.add(const Duration(days: 7, minutes: 5)),
      condition: HiveCondition.iii,
      queenSeen: false,
    );
    // Recorded later but happened earlier (e.g. synced from another device).
    await repository.finishInspection(
      hive: hive,
      startedAt: morning,
      finishedAt: morning.add(const Duration(minutes: 4)),
      condition: HiveCondition.i,
      queenSeen: true,
    );

    final current = (await repository.listHives(apiary.id)).single;
    expect(current.condition, HiveCondition.iii);
    expect(current.queenSeen, isFalse);
    final rows = await repository.database.getAll('SELECT * FROM inspections');
    expect(rows, hasLength(2));
  });

  test('las escrituras locales quedan en cola para sincronizar', () async {
    final apiary = await repository.createApiary('La Quebrada');
    await repository.createHive(apiaryId: apiary.id, code: '1');

    final batch = await repository.database.getCrudBatch();
    expect(batch!.crud.map((op) => op.table), ['apiaries', 'hives']);
    expect(batch.crud.first.opData!['owner_id'], isNull);
  });
}
