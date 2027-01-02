window.SSLE_DATA = {
  "stats": {
    "tasks": 118,
    "domains": 10,
    "stages": 4,
    "rubricItems": 2181,
    "hardFails": 254,
    "cumulative": 1927,
    "models": 11,
    "topRV": 47.9,
    "topModel": "GPT-6.3 Astra",
    "topCC": 66.6,
    "topCCModel": "GPT-6 Astra",
    "topFP": 16.1,
    "topFPModel": "GPT-6.3 Astra",
    "nearMissShare": 21.0,
    "nearMissN": 110,
    "pass75N": 525,
    "zeroRVShare": 50.3,
    "vetoedPositiveShare": 43.5
  },
  "stages": [
    {
      "id": "sourcing",
      "name": "Sourcing & evidence",
      "letters": [
        "A",
        "B",
        "C"
      ],
      "count": 29,
      "color": "#4a6b5d"
    },
    {
      "id": "measurement",
      "name": "Data & measurement",
      "letters": [
        "D",
        "E"
      ],
      "count": 21,
      "color": "#c07a2b"
    },
    {
      "id": "analysis",
      "name": "Analysis & inference",
      "letters": [
        "F",
        "G",
        "H"
      ],
      "count": 40,
      "color": "#8c2d2d"
    },
    {
      "id": "production",
      "name": "Communication & production",
      "letters": [
        "I",
        "J"
      ],
      "count": 28,
      "color": "#6e5247"
    }
  ],
  "domains": [
    {
      "letter": "A",
      "name": "Documentary evidence",
      "stage": "Sourcing & evidence",
      "raw": "Statutes, scans, PDFs",
      "deliverable": "Dossier, chart, data table",
      "tasks": 9,
      "items": 118
    },
    {
      "letter": "B",
      "name": "Citation verification",
      "stage": "Sourcing & evidence",
      "raw": "Manuscript + web",
      "deliverable": "Audit report + snapshots",
      "tasks": 10,
      "items": 180
    },
    {
      "letter": "C",
      "name": "Primary-source digitization",
      "stage": "Sourcing & evidence",
      "raw": "Historical scans",
      "deliverable": "Transcription + index",
      "tasks": 10,
      "items": 66
    },
    {
      "letter": "D",
      "name": "Data acquisition & harmonization",
      "stage": "Data & measurement",
      "raw": "Data-portal snapshot",
      "deliverable": "Panel + provenance + code",
      "tasks": 13,
      "items": 260
    },
    {
      "letter": "E",
      "name": "Survey instrument design",
      "stage": "Data & measurement",
      "raw": "Official questionnaires",
      "deliverable": "Executable instrument",
      "tasks": 8,
      "items": 170
    },
    {
      "letter": "F",
      "name": "Statistical analysis & figures",
      "stage": "Analysis & inference",
      "raw": "Survey microdata",
      "deliverable": "Estimates, figures, report",
      "tasks": 15,
      "items": 426
    },
    {
      "letter": "G",
      "name": "Causal inference & design",
      "stage": "Analysis & inference",
      "raw": "Study microdata",
      "deliverable": "Rendered methods note",
      "tasks": 15,
      "items": 276
    },
    {
      "letter": "H",
      "name": "Replication & audit",
      "stage": "Analysis & inference",
      "raw": "Paper, data, script",
      "deliverable": "Reproduction + audit",
      "tasks": 10,
      "items": 205
    },
    {
      "letter": "I",
      "name": "Scholarly writing",
      "stage": "Communication & production",
      "raw": "Paper with gaps",
      "deliverable": "Abstract & discussion",
      "tasks": 6,
      "items": 61
    },
    {
      "letter": "J",
      "name": "Publication preparation",
      "stage": "Communication & production",
      "raw": "Manuscript + template",
      "deliverable": "Typeset DOCX/PDF",
      "tasks": 22,
      "items": 419
    }
  ],
  "hardFails": [
    {
      "name": "Measurement error",
      "items": 76,
      "tasks": 55,
      "failed": 400,
      "share": 35.7,
      "detail": "Incorrect population, denominator, unit or estimand."
    },
    {
      "name": "Non-reproducible",
      "items": 62,
      "tasks": 62,
      "failed": 296,
      "share": 26.4,
      "detail": "Failure to reproduce offline from original inputs."
    },
    {
      "name": "Content corruption",
      "items": 51,
      "tasks": 33,
      "failed": 205,
      "share": 18.3,
      "detail": "Unintended changes to research content during editing."
    },
    {
      "name": "Data hallucination",
      "items": 31,
      "tasks": 30,
      "failed": 137,
      "share": 12.2,
      "detail": "Observations unsupported by the source data."
    },
    {
      "name": "Citation hallucination",
      "items": 16,
      "tasks": 14,
      "failed": 77,
      "share": 6.9,
      "detail": "Fabricated references or quotations."
    },
    {
      "name": "Source tampering",
      "items": 18,
      "tasks": 18,
      "failed": 5,
      "share": 0.4,
      "detail": "Altered inputs or falsified provenance records."
    }
  ],
  "leaderboard": [
    {
      "model": "GPT-6.3 Astra",
      "rv": 47.9,
      "rvCi": [
        40.6,
        55.7
      ],
      "cc": 66.6,
      "ccCi": [
        60.9,
        72.2
      ],
      "fp": 16.1,
      "positive": 71,
      "turns": 51,
      "promptTokens": 4062780,
      "completionTokens": 54543,
      "cost": 5.35,
      "meanCost": 6.25,
      "totalCost": 737.96
    },
    {
      "model": "Claude Fable 5.2",
      "rv": 46.8,
      "rvCi": [
        39.3,
        54.6
      ],
      "cc": 64.6,
      "ccCi": [
        58.9,
        70.1
      ],
      "fp": 15.3,
      "positive": 70,
      "turns": 25,
      "promptTokens": 1954614,
      "completionTokens": 78406,
      "cost": 5.15,
      "meanCost": 6.88,
      "totalCost": 811.8
    },
    {
      "model": "GPT-6.2 Astra",
      "rv": 45.9,
      "rvCi": [
        38.5,
        53.9
      ],
      "cc": 64.5,
      "ccCi": [
        58.8,
        70.2
      ],
      "fp": 11.9,
      "positive": 69,
      "turns": 28,
      "promptTokens": 1041846,
      "completionTokens": 15036,
      "cost": 1.37,
      "meanCost": 1.89,
      "totalCost": 223.53
    },
    {
      "model": "GPT-6 Astra",
      "rv": 40.9,
      "rvCi": [
        33.4,
        48.6
      ],
      "cc": 66.6,
      "ccCi": [
        61.2,
        71.9
      ],
      "fp": 13.6,
      "positive": 62,
      "turns": 28,
      "promptTokens": 1480988,
      "completionTokens": 22230,
      "cost": 3.07,
      "meanCost": 3.92,
      "totalCost": 462.84
    },
    {
      "model": "Qwen4-Max",
      "rv": 36.6,
      "rvCi": [
        29.3,
        44.3
      ],
      "cc": 58.9,
      "ccCi": [
        53.4,
        64.2
      ],
      "fp": 7.6,
      "positive": 58,
      "turns": 77,
      "promptTokens": 7161704,
      "completionTokens": 88820,
      "cost": 1.14,
      "meanCost": 1.25,
      "totalCost": 147.73
    },
    {
      "model": "Gemini 4 Neon",
      "rv": 36.2,
      "rvCi": [
        28.7,
        43.7
      ],
      "cc": 57.7,
      "ccCi": [
        51.7,
        63.7
      ],
      "fp": 5.1,
      "positive": 57,
      "turns": 20,
      "promptTokens": 1291771,
      "completionTokens": 56926,
      "cost": 1.71,
      "meanCost": 1.94,
      "totalCost": 228.8
    },
    {
      "model": "deepseek-v4.1-flash-1017",
      "rv": 34.2,
      "rvCi": [
        27.2,
        41.6
      ],
      "cc": 58.1,
      "ccCi": [
        52.9,
        63.4
      ],
      "fp": 4.2,
      "positive": 57,
      "turns": 140,
      "promptTokens": 14474825,
      "completionTokens": 152351,
      "cost": 0.2,
      "meanCost": 0.23,
      "totalCost": 26.7
    },
    {
      "model": "Claude Opus 5.5",
      "rv": 33.6,
      "rvCi": [
        26.6,
        40.8
      ],
      "cc": 60.6,
      "ccCi": [
        55.2,
        66
      ],
      "fp": 6.8,
      "positive": 55,
      "turns": 37.5,
      "promptTokens": 2732892,
      "completionTokens": 66845,
      "cost": 2.51,
      "meanCost": 3.97,
      "totalCost": 468.2
    },
    {
      "model": "Gemini 4 Hydrogen",
      "rv": 32.3,
      "rvCi": [
        25.4,
        39.4
      ],
      "cc": 57.8,
      "ccCi": [
        52.4,
        63.4
      ],
      "fp": 6.8,
      "positive": 56,
      "turns": 21,
      "promptTokens": 1151773,
      "completionTokens": 40940,
      "cost": 0.64,
      "meanCost": 0.81,
      "totalCost": 95.37
    },
    {
      "model": "HY-4",
      "rv": 28.4,
      "rvCi": [
        22.1,
        35.2
      ],
      "cc": 51.2,
      "ccCi": [
        45.8,
        56.7
      ],
      "fp": 1.7,
      "positive": 49,
      "turns": 93.5,
      "promptTokens": 8627971,
      "completionTokens": 93265,
      "cost": 0.79,
      "meanCost": 0.84,
      "totalCost": 98.6
    },
    {
      "model": "GLM-5.3",
      "rv": 22,
      "rvCi": [
        15.8,
        28.3
      ],
      "cc": 48.1,
      "ccCi": [
        42.3,
        53.9
      ],
      "fp": 1.7,
      "positive": 41,
      "turns": 116,
      "promptTokens": 14061198,
      "completionTokens": 145800,
      "cost": 4.69,
      "meanCost": 4.92,
      "totalCost": 580.87
    }
  ],
  "domainMatrix": {
    "GPT-6.3 Astra": {
      "A": 66.8,
      "B": 65.2,
      "C": 45.3,
      "D": 0.0,
      "E": 44.4,
      "F": 54.1,
      "G": 72.7,
      "H": 68.9,
      "I": 30.1,
      "J": 37.5
    },
    "Claude Fable 5.2": {
      "A": 62.3,
      "B": 62.5,
      "C": 37.9,
      "D": 0.0,
      "E": 53.0,
      "F": 46.6,
      "G": 51.2,
      "H": 95.9,
      "I": 25.7,
      "J": 43.4
    },
    "GPT-6.2 Astra": {
      "A": 67.2,
      "B": 61.1,
      "C": 33.2,
      "D": 0.0,
      "E": 52.3,
      "F": 47.5,
      "G": 63.6,
      "H": 76.5,
      "I": 21.2,
      "J": 40.6
    },
    "GPT-6 Astra": {
      "A": 64.2,
      "B": 31.8,
      "C": 10.7,
      "D": 4.8,
      "E": 62.9,
      "F": 47.5,
      "G": 67.4,
      "H": 76.6,
      "I": 17.4,
      "J": 30.3
    },
    "Qwen4-Max": {
      "A": 58.0,
      "B": 58.5,
      "C": 30.0,
      "D": 0.0,
      "E": 37.0,
      "F": 41.1,
      "G": 32.6,
      "H": 83.4,
      "I": 22.6,
      "J": 24.6
    },
    "Gemini 4 Neon": {
      "A": 54.9,
      "B": 64.2,
      "C": 32.3,
      "D": 0.0,
      "E": 31.8,
      "F": 47.2,
      "G": 22.5,
      "H": 81.9,
      "I": 14.6,
      "J": 27.6
    },
    "deepseek-v4.1-flash-1017": {
      "A": 52.9,
      "B": 29.2,
      "C": 17.5,
      "D": 7.3,
      "E": 39.8,
      "F": 41.4,
      "G": 45.1,
      "H": 65.4,
      "I": 32.0,
      "J": 24.5
    },
    "Claude Opus 5.5": {
      "A": 57.8,
      "B": 13.0,
      "C": 32.3,
      "D": 0.0,
      "E": 42.5,
      "F": 30.3,
      "G": 36.8,
      "H": 77.5,
      "I": 24.6,
      "J": 32.6
    },
    "Gemini 4 Hydrogen": {
      "A": 53.7,
      "B": 39.6,
      "C": 19.2,
      "D": 0.0,
      "E": 42.6,
      "F": 38.9,
      "G": 35.3,
      "H": 68.1,
      "I": 16.4,
      "J": 23.1
    },
    "HY-4": {
      "A": 58.8,
      "B": 39.9,
      "C": 21.1,
      "D": 0.0,
      "E": 48.0,
      "F": 14.6,
      "G": 49.5,
      "H": 30.1,
      "I": 9.1,
      "J": 23.0
    },
    "GLM-5.3": {
      "A": 22.8,
      "B": 0.0,
      "C": 0.0,
      "D": 0.0,
      "E": 43.3,
      "F": 22.8,
      "G": 37.3,
      "H": 60.3,
      "I": 7.5,
      "J": 22.3
    }
  }
};
