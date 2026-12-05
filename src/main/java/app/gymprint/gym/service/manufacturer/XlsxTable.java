package app.gymprint.gym.service.manufacturer;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.zip.ZipEntry;
import java.util.zip.ZipException;
import java.util.zip.ZipInputStream;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

/**
 * Liest das erste Tabellenblatt einer Excel-Datei (xlsx, Office Open XML) als Tabelle aus Text (#133, ADR 0103), ohne
 * Bibliothek: Zip und StAX aus dem JDK. Gelesen werden nur Arbeitsmappe, Beziehungen, gemeinsame Texte und das Blatt.
 *
 * <p>Schutz: Die entpackte Größe wird beim Lesen gezählt (nicht aus dem Zip-Kopf übernommen), je Eintrag und gesamt
 * begrenzt, ebenso die Zahl der Einträge und das Verhältnis von entpackt zu gepackt (Zip-Bombe). XML ohne DTD und ohne
 * externe Entitäten: eine DOCTYPE-Angabe weist die Datei ab. Zellen mit Formel werden als Formel gekennzeichnet
 * ({@code =} vorangestellt), damit die Zeilenprüfung sie abweist; ausgewertet wird nichts.
 */
final class XlsxTable {

    static final long MAX_ENTRY_BYTES = 20L * 1024 * 1024;
    static final long MAX_TOTAL_BYTES = 50L * 1024 * 1024;
    static final int MAX_ENTRIES = 1000;
    static final int MAX_RATIO = 200;

    private static final String REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";

    private XlsxTable() {}

    /** Beginnt der Inhalt wie ein Zip-Archiv? */
    static boolean looksLikeXlsx(byte[] content) {
        return content.length >= 4 && content[0] == 'P' && content[1] == 'K' && content[2] == 3 && content[3] == 4;
    }

    static List<List<String>> read(byte[] content, int maxRows, int maxCell) {
        Map<String, byte[]> parts = unzip(content);
        String sheetPath = firstSheet(parts);
        byte[] sheet = parts.get(sheetPath);
        if (sheet == null) {
            throw new ManufacturerFileException("xlsx-structure");
        }
        List<String> shared = parts.containsKey("xl/sharedStrings.xml") ? sharedStrings(parts.get("xl/sharedStrings.xml"), maxCell) : List.of();
        return rows(sheet, shared, maxRows, maxCell);
    }

    private static Map<String, byte[]> unzip(byte[] content) {
        Map<String, byte[]> parts = new HashMap<>();
        long total = 0;
        int entries = 0;
        try (ZipInputStream zip = new ZipInputStream(new ByteArrayInputStream(content))) {
            ZipEntry entry;
            while ((entry = zip.getNextEntry()) != null) {
                if (++entries > MAX_ENTRIES) {
                    throw new ManufacturerFileException("zip-bomb");
                }
                String name = entry.getName();
                boolean wanted =
                    name.equals("xl/workbook.xml") ||
                    name.equals("xl/_rels/workbook.xml.rels") ||
                    name.equals("xl/sharedStrings.xml") ||
                    (name.startsWith("xl/worksheets/") && name.endsWith(".xml") && !name.contains("/_rels/"));
                long read = 0;
                ByteArrayOutputStream out = wanted ? new ByteArrayOutputStream() : null;
                byte[] buffer = new byte[8192];
                int n;
                while ((n = zip.read(buffer)) > 0) {
                    read += n;
                    total += n;
                    if (read > MAX_ENTRY_BYTES || total > MAX_TOTAL_BYTES || total > (long) content.length * MAX_RATIO) {
                        throw new ManufacturerFileException("zip-bomb");
                    }
                    if (out != null) {
                        out.write(buffer, 0, n);
                    }
                }
                if (out != null) {
                    parts.put(name, out.toByteArray());
                }
            }
        } catch (ZipException e) {
            throw new ManufacturerFileException("xlsx-structure");
        } catch (IOException e) {
            throw new ManufacturerFileException("xlsx-structure");
        }
        if (parts.isEmpty()) {
            throw new ManufacturerFileException("xlsx-structure");
        }
        return parts;
    }

    /** Pfad des ersten Blatts laut Arbeitsmappe und Beziehungen; ohne diese Angaben {@code sheet1.xml}. */
    private static String firstSheet(Map<String, byte[]> parts) {
        byte[] workbook = parts.get("xl/workbook.xml");
        byte[] rels = parts.get("xl/_rels/workbook.xml.rels");
        if (workbook == null || rels == null) {
            return "xl/worksheets/sheet1.xml";
        }
        String relationId = null;
        try {
            XMLStreamReader reader = reader(workbook);
            while (reader.hasNext() && relationId == null) {
                if (next(reader) == XMLStreamConstants.START_ELEMENT && "sheet".equals(reader.getLocalName())) {
                    relationId = reader.getAttributeValue(REL, "id");
                }
            }
            if (relationId == null) {
                return "xl/worksheets/sheet1.xml";
            }
            XMLStreamReader relations = reader(rels);
            while (relations.hasNext()) {
                if (next(relations) == XMLStreamConstants.START_ELEMENT && "Relationship".equals(relations.getLocalName()) && relationId.equals(relations.getAttributeValue(null, "Id"))) {
                    String target = relations.getAttributeValue(null, "Target");
                    if (target == null || target.contains("..")) {
                        throw new ManufacturerFileException("xlsx-structure");
                    }
                    return target.startsWith("/") ? target.substring(1) : "xl/" + target;
                }
            }
        } catch (XMLStreamException e) {
            throw new ManufacturerFileException("xlsx-structure");
        }
        return "xl/worksheets/sheet1.xml";
    }

    private static List<String> sharedStrings(byte[] xml, int maxCell) {
        List<String> strings = new ArrayList<>();
        try {
            XMLStreamReader reader = reader(xml);
            StringBuilder current = null;
            int phonetic = 0;
            while (reader.hasNext()) {
                int event = next(reader);
                if (event == XMLStreamConstants.START_ELEMENT) {
                    switch (reader.getLocalName()) {
                        case "si" -> current = new StringBuilder();
                        case "rPh" -> phonetic++;
                        case "t" -> {
                            if (current != null && phonetic == 0) {
                                current.append(reader.getElementText());
                                if (current.length() > maxCell) {
                                    throw new ManufacturerFileException("cell-too-long");
                                }
                            }
                        }
                        default -> {}
                    }
                } else if (event == XMLStreamConstants.END_ELEMENT) {
                    if ("rPh".equals(reader.getLocalName())) {
                        phonetic--;
                    } else if ("si".equals(reader.getLocalName()) && current != null) {
                        strings.add(current.toString());
                        current = null;
                    }
                }
            }
        } catch (XMLStreamException e) {
            throw new ManufacturerFileException("xlsx-structure");
        }
        return strings;
    }

    private static List<List<String>> rows(byte[] xml, List<String> shared, int maxRows, int maxCell) {
        TreeMap<Integer, TreeMap<Integer, String>> cells = new TreeMap<>();
        try {
            XMLStreamReader reader = reader(xml);
            int rowIndex = 0;
            int columnIndex = -1;
            String type = null;
            String value = null;
            boolean formula = false;
            StringBuilder inline = null;
            while (reader.hasNext()) {
                int event = next(reader);
                if (event == XMLStreamConstants.START_ELEMENT) {
                    switch (reader.getLocalName()) {
                        case "row" -> {
                            String r = reader.getAttributeValue(null, "r");
                            rowIndex = r == null ? rowIndex + 1 : parseRow(r);
                            columnIndex = -1;
                            if (rowIndex > maxRows + 1) {
                                throw new ManufacturerFileException("too-many-rows");
                            }
                        }
                        case "c" -> {
                            String ref = reader.getAttributeValue(null, "r");
                            columnIndex = ref == null ? columnIndex + 1 : column(ref);
                            type = reader.getAttributeValue(null, "t");
                            value = null;
                            formula = false;
                            inline = null;
                        }
                        case "f" -> formula = true;
                        case "v" -> value = reader.getElementText();
                        case "is" -> inline = new StringBuilder();
                        case "t" -> {
                            if (inline != null) {
                                inline.append(reader.getElementText());
                            }
                        }
                        default -> {}
                    }
                } else if (event == XMLStreamConstants.END_ELEMENT && "c".equals(reader.getLocalName())) {
                    String text = cellText(type, value, inline, shared);
                    if (formula) {
                        text = "=" + (text == null ? "" : text);
                    }
                    if (text != null && !text.isEmpty()) {
                        if (text.length() > maxCell) {
                            throw new ManufacturerFileException("cell-too-long");
                        }
                        if (columnIndex > 200) {
                            throw new ManufacturerFileException("xlsx-structure");
                        }
                        cells.computeIfAbsent(rowIndex, key -> new TreeMap<>()).put(columnIndex, text);
                    }
                }
            }
        } catch (XMLStreamException e) {
            throw new ManufacturerFileException("xlsx-structure");
        }
        List<List<String>> rows = new ArrayList<>();
        for (TreeMap<Integer, String> row : cells.values()) {
            int width = row.lastKey() + 1;
            List<String> values = new ArrayList<>(width);
            for (int i = 0; i < width; i++) {
                values.add(row.getOrDefault(i, ""));
            }
            rows.add(values);
        }
        return rows;
    }

    private static String cellText(String type, String value, StringBuilder inline, List<String> shared) {
        if ("inlineStr".equals(type)) {
            return inline == null ? null : inline.toString();
        }
        if ("s".equals(type)) {
            try {
                int index = Integer.parseInt(value == null ? "" : value.strip());
                if (index < 0 || index >= shared.size()) {
                    throw new ManufacturerFileException("xlsx-structure");
                }
                return shared.get(index);
            } catch (NumberFormatException e) {
                throw new ManufacturerFileException("xlsx-structure");
            }
        }
        if ("b".equals(type)) {
            return "1".equals(value) ? "TRUE" : "FALSE";
        }
        return value;
    }

    /** Spalte aus einem Zellbezug wie {@code AB12} (0 = A). */
    static int column(String ref) {
        int column = 0;
        int i = 0;
        while (i < ref.length() && Character.isLetter(ref.charAt(i))) {
            column = column * 26 + (Character.toUpperCase(ref.charAt(i)) - 'A' + 1);
            i++;
            if (column > 16384) {
                throw new ManufacturerFileException("xlsx-structure");
            }
        }
        if (column == 0) {
            throw new ManufacturerFileException("xlsx-structure");
        }
        return column - 1;
    }

    private static int parseRow(String value) {
        try {
            int row = Integer.parseInt(value);
            if (row < 1) {
                throw new ManufacturerFileException("xlsx-structure");
            }
            return row;
        } catch (NumberFormatException e) {
            throw new ManufacturerFileException("xlsx-structure");
        }
    }

    private static XMLStreamReader reader(byte[] xml) throws XMLStreamException {
        XMLInputFactory factory = XMLInputFactory.newFactory();
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setProperty(XMLInputFactory.IS_REPLACING_ENTITY_REFERENCES, false);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        InputStream in = new ByteArrayInputStream(xml);
        return factory.createXMLStreamReader(in);
    }

    /** Nächstes Ereignis; eine DTD oder eine Entität weist die Datei ab (keine externen Entitäten, kein Entity-Bomb). */
    private static int next(XMLStreamReader reader) throws XMLStreamException {
        int event = reader.next();
        if (event == XMLStreamConstants.DTD || event == XMLStreamConstants.ENTITY_REFERENCE || event == XMLStreamConstants.ENTITY_DECLARATION) {
            throw new ManufacturerFileException("xml-entities");
        }
        return event;
    }
}
