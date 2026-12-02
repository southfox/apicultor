# apicultor

Cuaderno de campo apícola offline-first para Android, iPhone y web (Flutter).

## Desarrollo

- Plataformas: Android, iOS y web. Datos locales con [PowerSync](https://www.powersync.com) (SQLite); la sincronización con Supabase llega en el hito M2.
- Web: los archivos `web/powersync_*.worker.js` y `web/sqlite3.wasm` vienen de `dart run powersync:setup_web`; regenerarlos al actualizar PowerSync.
- Tests en macOS: `brew install sqlite` y `./tool/fetch_powersync_core.sh`, luego `flutter test`.
- Tareas y hitos: https://github.com/users/southfox/projects/7
