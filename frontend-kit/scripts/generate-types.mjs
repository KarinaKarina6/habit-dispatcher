// Генератор TS-типов из contracts/openapi.json без внешних зависимостей.
// Запуск: npm run generate:types

import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const scriptDir = dirname(fileURLToPath(import.meta.url));
const sourcePath = resolve(scriptDir, '..', '..', 'contracts', 'openapi.json');
const outputPath = resolve(scriptDir, '..', 'src', 'types', 'api.ts');

const isIdentifier = (name) => /^[A-Za-z_$][A-Za-z0-9_$]*$/.test(name);
const key = (name) => (isIdentifier(name) ? name : JSON.stringify(name));

function union(parts) {
  return parts.join(' | ');
}

function group(type, needed) {
  return needed ? `(${type})` : type;
}

function typeOf(schema, { inUnion = false } = {}) {
  if (!schema || typeof schema !== 'object') return 'unknown';
  if (typeof schema.$ref === 'string') return schema.$ref.split('/').pop();

  const variants = schema.oneOf ?? schema.anyOf;
  if (Array.isArray(variants) && variants.length) {
    const text = union(variants.map((item) => typeOf(item, { inUnion: true })));
    return group(text, inUnion && variants.length > 1);
  }

  if (Array.isArray(schema.type)) {
    const text = union(schema.type.map((item) => typeOf({ type: item }, { inUnion: true })));
    return group(text, inUnion && schema.type.length > 1);
  }

  if (Array.isArray(schema.enum) && schema.enum.length) {
    const values = schema.enum.map((value) =>
      typeof value === 'string' ? JSON.stringify(value) : String(value),
    );
    return group(union(values), inUnion && values.length > 1);
  }

  switch (schema.type) {
    case 'object': {
      const properties = schema.properties ?? {};
      const required = schema.required ?? [];
      const lines = Object.entries(properties).map(([name, property]) => {
        const optional = required.includes(name) ? '' : '?';
        return `${key(name)}${optional}: ${typeOf(property)};`;
      });
      if (schema.additionalProperties && schema.additionalProperties !== true) {
        lines.push(`[key: string]: ${typeOf(schema.additionalProperties)};`);
      } else if (!lines.length) {
        lines.push('[key: string]: unknown;');
      }
      return group(`{\n${lines.map((line) => `  ${line}`).join('\n')}\n}`, inUnion);
    }
    case 'array':
      return `${group(typeOf(schema.items ?? {}, { inUnion: true }), true)}[]`;
    case 'integer':
    case 'number':
      return 'number';
    case 'string':
      return 'string';
    case 'boolean':
      return 'boolean';
    case 'null':
      return 'null';
    default:
      return 'unknown';
  }
}

function renderSchema(name, schema) {
  if (schema.type === 'object' && schema.properties && !schema.oneOf && !schema.anyOf) {
    const required = schema.required ?? [];
    const lines = Object.entries(schema.properties).map(([propertyName, property]) => {
      const optional = required.includes(propertyName) ? '' : '?';
      return `  ${key(propertyName)}${optional}: ${typeOf(property)};`;
    });
    if (schema.additionalProperties && schema.additionalProperties !== true) {
      lines.push(`  [key: string]: ${typeOf(schema.additionalProperties)};`);
    }
    return `export interface ${name} {\n${lines.join('\n')}\n}`;
  }
  return `export type ${name} = ${typeOf(schema)};`;
}

const openapi = JSON.parse(readFileSync(sourcePath, 'utf-8'));
const schemas = openapi.components?.schemas ?? {};
const declarations = Object.keys(schemas)
  .sort()
  .map((name) => renderSchema(name, schemas[name]));

const output = [
  '// Сгенерировано из contracts/openapi.json командой `npm run generate:types`.',
  '// Не редактировать вручную: изменения сначала вносятся в контракт.',
  '',
  ...declarations.flatMap((declaration) => [declaration, '']),
].join('\n');

writeFileSync(outputPath, output, 'utf-8');
console.log(`Types written to ${outputPath}`);
