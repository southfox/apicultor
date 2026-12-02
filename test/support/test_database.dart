import 'dart:ffi';
import 'dart:io';

import 'package:apicultor/data/schema.dart';
import 'package:path/path.dart' as path;
import 'package:powersync/powersync.dart';
import 'package:powersync/sqlite3_common.dart';
import 'package:powersync/sqlite3_open.dart' as sqlite_open;
import 'package:powersync/sqlite_async.dart';

/// macOS's bundled SQLite cannot load extensions, so host tests use
/// Homebrew's (`brew install sqlite`) plus the PowerSync extension fetched by
/// `tool/fetch_powersync_core.sh` into the project root.
const _homebrewSqlite = '/opt/homebrew/opt/sqlite/lib/libsqlite3.dylib';

class _HostOpenFactory extends PowerSyncOpenFactory {
  _HostOpenFactory({required super.path});

  @override
  CommonDatabase open(SqliteOpenOptions options) {
    // Runs inside each connection isolate, so the override is set there.
    sqlite_open.open.overrideFor(
      sqlite_open.OperatingSystem.macOS,
      () => DynamicLibrary.open(_homebrewSqlite),
    );
    return super.open(options);
  }

  @override
  String getLibraryForPlatform({String? path}) =>
      File('libpowersync.dylib').absolute.path;
}

Future<PowerSyncDatabase> openTestDatabase(Directory dir) async {
  final database = PowerSyncDatabase.withFactory(
    _HostOpenFactory(path: path.join(dir.path, 'test.db')),
    schema: schema,
  );
  await database.initialize();
  return database;
}
