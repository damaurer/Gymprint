package app.gymprint.importexport.service;

import app.gymprint.account.data.UserDataReader;
import java.util.function.Function;

/** Geöffnete Datei (#94): Quelle je Abschnitt und Angaben zur Datei für die Vorschau. */
public record ImportSource(Function<String, UserDataReader> readers, ImportSummaryDto.SourceDto details) {}
