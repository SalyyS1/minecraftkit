package io.github.salyys1.bossstage.data;

/** A text in the two languages of the boss files. */
public record LocalText(String en, String vi) {
    public String in(String language) {
        String text = "vi".equals(language) ? vi : en;
        return text == null || text.isBlank() ? en : text;
    }
}
