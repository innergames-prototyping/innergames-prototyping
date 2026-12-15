import tseslint from 'typescript-eslint';

// The rules docs/project/CodeGuidelines.md names for TypeScript.
/** @type {import('eslint').Linter.RulesRecord} */
const codeGuidelines = {
  'max-lines-per-function': ['error', { max: 40, skipBlankLines: true, skipComments: true }],
  'max-lines': ['error', { max: 300, skipBlankLines: true, skipComments: true }],
  // A placeholder keeps its props in the signature for the issue that fills it in.
  '@typescript-eslint/no-unused-vars': ['error', { argsIgnorePattern: '^_' }],
  'max-params': ['error', 4],
  'max-depth': ['error', 3],
  'no-empty': 'error',
  '@typescript-eslint/no-floating-promises': 'error',
  '@typescript-eslint/no-explicit-any': 'error',
  '@typescript-eslint/no-non-null-assertion': 'error',
  '@typescript-eslint/ban-ts-comment': [
    'error',
    {
      'ts-expect-error': 'allow-with-description',
      'ts-ignore': true,
      minimumDescriptionLength: 10,
    },
  ],
  '@typescript-eslint/naming-convention': [
    'error',
    {
      selector: ['function', 'parameter', 'classMethod'],
      format: ['camelCase', 'PascalCase'],
      leadingUnderscore: 'allow',
    },
    {
      selector: 'variable',
      format: ['camelCase', 'PascalCase', 'UPPER_CASE'],
      // Names from the API keep its snake_case.
      filter: { regex: '_', match: false },
    },
    { selector: 'typeLike', format: ['PascalCase'] },
  ],
};

export default tseslint.config(
  { ignores: ['dist', 'src/api/schema.ts'] },
  tseslint.configs.recommendedTypeChecked,
  {
    languageOptions: { parserOptions: { projectService: true } },
    rules: codeGuidelines,
  },
  {
    // A describe block is a function too, and it holds many tests.
    files: ['**/*.test.{ts,tsx}'],
    rules: { 'max-lines-per-function': 'off' },
  },
);
