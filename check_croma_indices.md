# Croma Digital Exclusion Indices Availability Check

**Date**: December 12, 2026  
**MCP Servers**: Croma | Government Data ✅ Connected, ClickHouse | Government Data ✅ Connected  
**Model**: nemotron-3.5-lightning-free  

## 📊 **Availability Table**

| Index | Proposed Data Source | Available in Croma? | Croma Tool | Notes |
|-------|---------------------|---------------------|------------|-------|
| **Digital literacy** | MinTIC — Índice de Brecha Digital 2025 | ❌ **No** | N/A | Not directly available. ENTC module has some internet access variables but not a formal "digital literacy index". |
| **Internet connectivity** | CRC — Mobile coverage data | ⚠️ **Partial** | `dane_microdata_entic` | ENTC has internet access variables (P2524, P1093, P2528, P1095) but NOT formal CRC mobile coverage data. |
| **Device ownership and skills** | DANE — ENTIC | ✅ **Yes** | `dane_microdata_entic` | Fully available. Returns household-level data on device ownership, internet access, connection types, reasons for non-use. |
| **Business connectivity** | DANE — EMICRON 2025 | ✅ **Yes** | `dane_microdata_emicron` | Fully available. Microbusiness data including internet use (P2524), connection type (P2528), reasons for non-use (P1095), email access (P3000). |
| **Financial inclusion** | Banca de las Oportunidades — RIF 2025 | ❌ **No** | N/A | Not found in Croma tool list. RIF (Registro de Intermediarios Financieros) data not currently available. |
| **Economic informality** | DANE — CENU 2024 | ⚠️ **Partial** | `dane_microdata_emicron` | EMICRON has business informality-related variables (registration, RUT, accounting) but NOT CENU (Census of Economic Units) directly. |
| **Socioeconomic vulnerability** | DANE — ECV | ✅ **Yes** | `dane_microdata_ecv` | Fully available. Household-level poverty, education, housing conditions, socioeconomic deprivation indicators. |
| **Local population distribution** | DANE — CNPV Geovisor | ❌ **No** | N/A | Not found in available Croma tools. CNPV 2018 geovisor data not directly accessible. |

## 🛠️ **Working Croma Tools Summary**

### ✅ Fully Available Tools:

1. **`dane_microdata_entic`** (ENTIC module)
   - Year: 2024
   - Variables: Device ownership, internet access (P2524), connection type (P2528), reasons for non-use (P1095), email access (P3000)
   - Geographic: department_code, zone (rural/urban)
   - Weight: FEX_C expansion factor
   - Records: 20 per query, pagination supported

2. **`dane_microdata_geih`** (GEIH module)
   - Year: 2024
   - Variables: Labor informality, employment/unemployment, sex/age breakdown, disability indicators
   - Purpose: Worker informality (separate from economic-unit informality)

3. **`dane_microdata_emicron`** (EMICRON module)
   - Year: 2024
   - Variables: Microbusiness characteristics, internet use, connection type, payment methods, RUT, accounting practices
   - Business registration, economic activity (GRUPOS12), owner age/sex
   - Purpose: Business connectivity and formality assessment

4. **`dane_microdata_ecv`** (ECV module)
   - Year: 2024
   - Variables: Household vulnerability, poverty, education, housing conditions
   - Purpose: Socioeconomic context for assistance allocation

5. **`dane_microdata_pobreza`** (Poverty module)
   - Year: 2024
   - Variables: Poverty indicators, multidimensional deprivation

6. **`dane_microdata_variables`** (Variable dictionaries)
   - Purpose: Look up variable names, codes, and dictionaries for all modules

7. **`dane_microdata_query`** (Custom queries)
   - Purpose: Query specific variables across modules
   - Parameters: module, year, variables (array), limit, department_code (optional)

### ❌ Not Available:

- Digital literacy index (MinTIC Índice de Brecha Digital 2025)
- CRC mobile coverage data
- Banca de las Oportunidades RIF 2025
- DANE CNPV Geovisor data
- CENU 2024 Census of Economic Units (directly)
- Financial inclusion data from Banca de las Oportunidades

## 💡 **Recommended Approach**

Based on available Croma data, here's what we can actually implement:

### **Using Available Indicators:**

1. **Internet Connectivity (from ENTC/ENTIC)**:
   - P2524: Internet use or access (yes/no)
   - P2528: Connection type (2G/3G/4G/5G/wifi/mobile data)
   - P1093: Internet at business location
   - P1095: Reasons for not using internet

2. **Device Ownership (from ENTC/ENTIC)**:
   - Device access variables available in household survey

3. **Business Connectivity (from EMICRON)**:
   - P2524: Internet use at business
   - P2528: Connection type
   - P1095: Reasons for not having internet
   - Email access (P3000)

4. **Socioeconomic Vulnerability (from ECV)**:
   - Poverty indicators
   - Housing conditions
   - Education levels
   - Deprivation variables

### **Mapping to Original Proposal:**

| Original Index | Croma Alternative | Data Available |
|----------------|-------------------|----------------|
| Digital literacy | ❌ Not available | Use internet access + device ownership as proxy |
| Internet connectivity | ✅ ENTC variables | P2524, P2528, P1093, P1095 |
| Device ownership/skills | ✅ ENTC | Device access variables |
| Business connectivity | ✅ EMICRON | Internet use, connection type |
| Financial inclusion | ❌ Not available | Not in Croma catalogue |
| Economic informality | ⚠️ EMICRON partial | Business registration, RUT, accounting |
| Socioeconomic vulnerability | ✅ ECV | Poverty, education, housing |
| Local population distribution | ❌ Not available | Not in Croma catalogue |

## 📧 **Email to Croma Team**

**Suggested follow-up**: Given these gaps, an email to Croma could request addition of:

1. **Digital literacy index** (MinTIC Índice de Brecha Digital)
2. **CRC mobile coverage data** integration
3. **Banca de las Oportunidades RIF** financial inclusion data
4. **CNPV Geovisor** population distribution data
5. **CENU 2024** economic unit census data

**Priority**: Based on the territorial recovery platform needs, the highest-value additions would be:
1. Digital literacy index (critical for assisted registration)
2. Financial inclusion data (for payment destination validation)
3. CNPV population distribution (for geographic allocation)
