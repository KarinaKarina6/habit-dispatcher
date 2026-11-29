// JSON-примеры лежат в ../contracts вне каталога frontend-kit.
// С moduleResolution "Bundler" TypeScript не резолвит такие импорты сам,
// поэтому объявляем форму любого JSON-импорта; моки приводят его к OptimizeResponse.
declare module '*.json' {
  const value: unknown;
  export default value;
}
