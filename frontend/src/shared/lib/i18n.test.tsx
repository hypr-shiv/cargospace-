// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { I18nProvider, LanguageSwitcher, useI18n } from "./i18n";

function LocaleProbe() {
  const { t } = useI18n();
  return (
    <div>
      <span>{t("brand")}</span>
      <LanguageSwitcher />
    </div>
  );
}

describe("i18n EN/HI/MR localization", () => {
  it("switches UI copy across English, Hindi, and Marathi", () => {
    render(
      <I18nProvider>
        <LocaleProbe />
      </I18nProvider>
    );

    expect(screen.getByText("CargoShare")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "हिं" }));
    expect(screen.getByText("कार्गोशेयर")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "म" }));
    expect(screen.getByText("कार्गोशेअर")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "EN" }));
    expect(screen.getByText("CargoShare")).toBeTruthy();
  });
});
