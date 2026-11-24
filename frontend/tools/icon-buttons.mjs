// Findet Schaltflächen und Links, die nur ein Symbol enthalten und keinen Namen haben (#33, WCAG 4.1.2).
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

const NAME_ATTRIBUTE = /\s(\[attr\.)?aria-label(ledby)?\]?=|\s\[ariaLabel\]=/;

/** Liefert alle <button> und <a> ohne zugänglichen Namen, die ein gp-icon enthalten. */
export function unnamedIconControls(template) {
  const findings = [];
  for (const match of template.matchAll(/<(button|a)\b([^>]*)>([\s\S]*?)<\/\1>/g)) {
    const [element, , attributes, content] = match;
    if (!content.includes('<gp-icon')) continue;
    if (NAME_ATTRIBUTE.test(attributes)) continue;
    const labelledIcon = /<gp-icon\b[^>]*\s(\[label\]|label)=/.test(content);
    const visibleText = content
      .replace(/<gp-icon\b[^>]*>(<\/gp-icon>)?/g, '')
      .replace(/<[^>]+>/g, '')
      .trim();
    if (!labelledIcon && !visibleText) findings.push(element.replace(/\s+/g, ' ').slice(0, 120));
  }
  return findings;
}

/** Alle Templates der App: .html-Dateien und eingebettete template:-Texte in .ts-Dateien. */
export function templates(directory = new URL('../src/app/', import.meta.url).pathname) {
  const result = [];
  for (const entry of readdirSync(directory, { withFileTypes: true, recursive: true })) {
    if (!entry.isFile()) continue;
    const path = join(entry.parentPath, entry.name);
    if (entry.name.endsWith('.html')) result.push({ path, template: readFileSync(path, 'utf8') });
    if (entry.name.endsWith('.ts') && !entry.name.endsWith('.spec.ts')) {
      for (const match of readFileSync(path, 'utf8').matchAll(/template:\s*`([\s\S]*?)`/g)) {
        result.push({ path, template: match[1] });
      }
    }
  }
  return result;
}
