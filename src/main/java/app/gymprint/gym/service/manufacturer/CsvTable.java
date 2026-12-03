package app.gymprint.gym.service.manufacturer;

import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/**
 * Liest eine CSV-Datei nach RFC 4180 als Tabelle aus Text (#133, ADR 0103): UTF-8 (BOM erlaubt), Trennzeichen Komma,
 * Semikolon oder Tabulator nach der Kopfzeile, Anführungszeichen mit Verdopplung. Grenzen für Zeilen und Zellen gelten
 * schon beim Lesen; was sie überschreitet, ist eine {@link ManufacturerFileException}.
 */
final class CsvTable {

    private CsvTable() {}

    static List<List<String>> read(byte[] content, int maxRows, int maxCell) {
        String text = decode(content);
        if (text.startsWith("﻿")) {
            text = text.substring(1);
        }
        char delimiter = delimiter(text);
        List<List<String>> rows = new ArrayList<>();
        List<String> row = new ArrayList<>();
        StringBuilder cell = new StringBuilder();
        boolean quoted = false;
        boolean any = false;
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (quoted) {
                if (c == '"') {
                    if (i + 1 < text.length() && text.charAt(i + 1) == '"') {
                        cell.append('"');
                        i++;
                    } else {
                        quoted = false;
                    }
                } else {
                    cell.append(c);
                }
            } else if (c == '"' && cell.isEmpty()) {
                quoted = true;
                any = true;
            } else if (c == delimiter) {
                row.add(cell.toString());
                cell.setLength(0);
                any = true;
            } else if (c == '\r' || c == '\n') {
                if (c == '\r' && i + 1 < text.length() && text.charAt(i + 1) == '\n') {
                    i++;
                }
                finishRow(rows, row, cell, any, maxRows);
                row = new ArrayList<>();
                any = false;
            } else {
                cell.append(c);
                any = true;
            }
            if (cell.length() > maxCell) {
                throw new ManufacturerFileException("cell-too-long");
            }
        }
        if (quoted) {
            throw new ManufacturerFileException("csv-quote");
        }
        finishRow(rows, row, cell, any, maxRows);
        return rows;
    }

    private static void finishRow(List<List<String>> rows, List<String> row, StringBuilder cell, boolean any, int maxRows) {
        if (!any && row.isEmpty() && cell.isEmpty()) {
            return;
        }
        row.add(cell.toString());
        cell.setLength(0);
        rows.add(row);
        if (rows.size() > maxRows + 1) {
            throw new ManufacturerFileException("too-many-rows");
        }
    }

    /** Häufigstes Trennzeichen in der Kopfzeile (außerhalb von Anführungszeichen), sonst Komma. */
    private static char delimiter(String text) {
        int comma = 0;
        int semicolon = 0;
        int tab = 0;
        boolean quoted = false;
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (c == '"') {
                quoted = !quoted;
            } else if (!quoted && (c == '\n' || c == '\r')) {
                break;
            } else if (!quoted && c == ',') {
                comma++;
            } else if (!quoted && c == ';') {
                semicolon++;
            } else if (!quoted && c == '\t') {
                tab++;
            }
        }
        if (semicolon > comma && semicolon >= tab) {
            return ';';
        }
        return tab > comma ? '\t' : ',';
    }

    private static String decode(byte[] content) {
        try {
            return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(content))
                .toString();
        } catch (CharacterCodingException e) {
            throw new ManufacturerFileException("encoding");
        }
    }
}
