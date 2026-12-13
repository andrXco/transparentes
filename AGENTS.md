# Flujo de colaboración de Transparentes

Estas instrucciones se aplican a todo el repositorio. Usa las pull requests (PR) del repositorio remoto como registro compartido de las solicitudes, revisiones y decisiones del equipo.

## Antes de empezar

- Usa `git` para las ramas, los commits y el push. Usa exclusivamente GitHub CLI (`gh`) para crear, consultar, actualizar, comentar y revisar PRs.
- Confirma el remoto con `git remote -v` y verifica tu propia cuenta con `gh auth status --hostname github.com`. Si falta una sesión válida, autentícate con `gh auth login --hostname github.com` y vuelve a comprobar el estado. Si hay varias cuentas, confirma cuál está activa antes de publicar.
- Ejecuta `git fetch origin` y revisa las PRs abiertas con `gh pr list --state open`. Si la solicitud ya tiene una PR, coordina el trabajo allí. Para una solicitud nueva, crea una rama de trabajo desde la rama base acordada y actualizada.

## Commits y pull requests

- Usa Conventional Commits 1.0.0 para los commits y los títulos de las PRs. Escribe `tipo(alcance): descripción`, con el tipo y el alcance en minúsculas y la descripción en imperativo. Usa `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `build`, `ci`, `chore` o `revert`. Ejemplo de título en inglés: `docs(workflow): document GitHub collaboration`.
- Mantén una PR por solicitud o cambio que se pueda revisar de forma independiente. Antes de publicar, revisa el diff y ejecuta las verificaciones pertinentes.
- Publica la rama de trabajo con `git push -u origin <rama>` y abre la PR con `gh pr create --draft` cuando te pidan subir el cambio. Si te piden que esté lista para revisión, créala sin `--draft`. Comparte el enlace de la PR.
- Escribe el título y la descripción de la PR en inglés, salvo que el equipo pida español. Usa `Summary`, `Changes`, `Testing` y `Notes` para explicar el objetivo, los cambios, las verificaciones y los pendientes. Indica qué verificaciones se ejecutaron y su resultado.

## Revisiones y decisiones

- Lee la conversación con `gh pr view <número> --comments` antes de intervenir en trabajo relacionado. Enlaza las PRs que se cruzan o dependen entre sí y anota qué queda por resolver.
- Registra en la PR correspondiente cada decisión acordada, su motivo y los pendientes relevantes. Si el equipo toma una decisión por chat o en persona, resume el acuerdo en GitHub para que se pueda retomar desde cualquier computador.
- Trabaja con los acuerdos registrados en GitHub. Mantén cada desacuerdo abierto en la PR hasta que el equipo confirme la decisión. Marca la PR como lista cuando corresponda y haz merge solo con autorización explícita.
