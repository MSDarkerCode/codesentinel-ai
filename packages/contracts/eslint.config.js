import shared from "@codesentinel/config/eslint";

// Generated types are rebuilt by `pnpm build` and checked by `check:generated`, not linted.
export default [...shared, { ignores: ["src/generated/**"] }];
