# Visualization notes

All six figures are produced by the pipeline with pandas plotting and saved to `reports/figures/`.

## Missing values per column, before and after cleaning

![Missing values per column, before and after cleaning](figures/fig1_missing_before_after.png)

Exact-name matching left 16% of rows without a country code; after cleaning only 3% remain (teams with no current country).

## Medals against GDP, 2024 (log scale)

![Medals against GDP, 2024 (log scale)](figures/fig2_medals_vs_gdp.png)

Across 87 medal-winning countries in 2024, GDP and medals have a rank correlation of 0.65: richer countries tend to win more, but the spread is wide - United States leads the medal table while several smaller economies sit far above the trend line. The x-axis is logarithmic because GDP spans several orders of magnitude, so equal horizontal distances are equal percentage differences.

## Top 15 countries by medals per million people, 2024

![Top 15 countries by medals per million people, 2024](figures/fig3_top15_per_million.png)

Grenada leads 2024 with 17.06 medals per million people, ahead of Dominica (15.10).

## Egypt medals at every Summer Games

![Egypt medals at every Summer Games](figures/fig4_egypt_medals.png)

Egypt won 41 medals in 12 of 30 Games, with a best of 6 in 2020; zero bars are Games without a medal, including those not attended. The 1960 medals were won as the United Arab Republic.

## Main numeric column before and after cleaning

![Main numeric column before and after cleaning](figures/fig5_total_before_after.png)

Raw rows include the tournament summary rows (maximum 1,080 medals); after cleaning the median stays 5 but the largest real team total is 248, so the summary row is the only extreme outlier removed.

## Rows matched in the main merge versus one source only

![Rows matched in the main merge versus one source only](figures/fig6_main_merge.png)

1,060 medal rows matched a population/GDP row; 371 medal rows had no indicator (mostly pre-1960 Games) and 13,236 indicator rows had no medal.
