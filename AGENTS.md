# Development commands

Start with `nix develop --command make help`.
Install dependencies with `nix develop --command make setup` and use
`nix develop --command make ci` for validation.

Backend schemas are the source of the generated frontend API types.
After a schema change, run `make codegen-types` inside the development shell.
Changes to implementation paths selected by the mutation configuration must
include test changes in the corresponding backend or frontend area.
