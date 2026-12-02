# apicultor

Cuaderno de campo apícola offline-first para Android, iPhone y web (Flutter).

## Flujo de trabajo

- Cada tarea es un issue del [proyecto](https://github.com/users/southfox/projects/7); la rama se llama `<issue>-<descripción>` y nunca se empuja a `main`.
- Al empujar una rama, CI abre o actualiza su pull request hacia `main` (`[no-pr]` en el último commit lo evita), corre `flutter analyze`, los tests y las builds de Android, iOS y web, y comenta el resultado en el PR y sus issues.
- Si todo pasa, el PR se fusiona solo y cierra sus issues (la etiqueta `no-automerge` lo impide). Los PR que cambian `.github/workflows/` se fusionan a mano.
- Después de cada merge en `main`, el workflow *Builds* genera un APK de Android, una app para el simulador de iOS y el sitio web, y deja los enlaces en el PR y sus issues.
