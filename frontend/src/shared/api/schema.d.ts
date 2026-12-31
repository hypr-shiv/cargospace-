/**
 * OpenAPI TypeScript schema matching FastAPI Phase 0 + Phase 1 endpoints.
 * Regenerate anytime with: npm run api:sync
 */
export interface components {
  schemas: {
    UserRole: "TRADER" | "PROVIDER" | "DRIVER" | "ADMIN";
    BusinessType: "INDIVIDUAL" | "PROPRIETORSHIP" | "PARTNERSHIP" | "LLP" | "PVT_LTD";
    VerificationStatus: "DRAFT" | "PENDING_REVIEW" | "APPROVED" | "REJECTED" | "SUSPENDED";
    TrustTier: "NONE" | "TIER_1" | "TIER_2";
    ProviderDocType: "PAN" | "GSTIN" | "BANK_PROOF" | "OWNER_ID" | "RC_SAMPLE" | "OTHER";
    DocStatus: "UPLOADED" | "VERIFIED" | "REJECTED";
    VehicleType:
      | "TATA_ACE"
      | "BOLERO_PICKUP"
      | "EICHER_14FT"
      | "EICHER_17FT"
      | "TRUCK_20FT"
      | "CONTAINER_32FT"
      | "OTHER";
    PermitType: "NATIONAL" | "STATE";
    AuthSyncRequest: {
      requested_role?: components["schemas"]["UserRole"];
      full_name?: string | null;
    };
    UserRead: {
      id: string;
      firebase_uid: string;
      role: components["schemas"]["UserRole"];
      full_name: string | null;
      phone: string | null;
      email: string | null;
      is_active: boolean;
      created_at: string;
    };
    AuthSyncResponse: {
      is_new_user: boolean;
      user: components["schemas"]["UserRead"];
    };
    ProviderApplyRequest: {
      business_name: string;
      business_type: components["schemas"]["BusinessType"];
      pan_number: string;
      gstin?: string | null;
      city: string;
      state: string;
      submit_for_review?: boolean;
    };
    DocumentPresignRequest: {
      doc_type: components["schemas"]["ProviderDocType"];
      file_name: string;
      content_type: "image/jpeg" | "image/png" | "image/webp" | "application/pdf";
      expiry_date?: string | null;
    };
    DocumentPresignResponse: {
      document_id: string;
      upload_url: string;
      object_key: string;
      expires_in_seconds: number;
    };
    ProviderDocumentRead: {
      id: string;
      doc_type: components["schemas"]["ProviderDocType"];
      file_name: string;
      content_type: string;
      status: components["schemas"]["DocStatus"];
      expiry_date: string | null;
      created_at: string;
      download_url: string | null;
    };
    VerificationHistoryRead: {
      id: string;
      actor_user_id: string;
      previous_status: components["schemas"]["VerificationStatus"];
      new_status: components["schemas"]["VerificationStatus"];
      assigned_tier: components["schemas"]["TrustTier"];
      notes: string | null;
      created_at: string;
    };
    ProviderProfileRead: {
      id: string;
      user_id: string;
      business_name: string;
      business_type: components["schemas"]["BusinessType"];
      pan_number: string;
      gstin: string | null;
      city: string;
      state: string;
      verification_status: components["schemas"]["VerificationStatus"];
      trust_tier: components["schemas"]["TrustTier"];
      rejection_reason: string | null;
      submitted_at: string | null;
      verified_at: string | null;
      created_at: string;
      documents: components["schemas"]["ProviderDocumentRead"][];
      history: components["schemas"]["VerificationHistoryRead"][];
    };
    TransportAssetCreate: {
      registration_number: string;
      vehicle_type: components["schemas"]["VehicleType"];
      internal_length_mm: number;
      internal_width_mm: number;
      internal_height_mm: number;
      door_width_mm: number;
      door_height_mm: number;
      clearance_mm?: number;
      max_payload_grams: number;
      rc_expiry_date: string;
      permit_type: components["schemas"]["PermitType"];
      permit_expiry_date: string;
      fitness_expiry_date: string;
      insurance_expiry_date: string;
    };
    TransportAssetRead: {
      id: string;
      provider_id: string;
      registration_number: string;
      vehicle_type: components["schemas"]["VehicleType"];
      internal_length_mm: number;
      internal_width_mm: number;
      internal_height_mm: number;
      door_width_mm: number;
      door_height_mm: number;
      clearance_mm: number;
      max_payload_grams: number;
      rc_expiry_date: string;
      permit_type: components["schemas"]["PermitType"];
      permit_expiry_date: string;
      fitness_expiry_date: string;
      insurance_expiry_date: string;
      is_active: boolean;
      created_at: string;
    };
    ProviderDecisionRequest: {
      decision: "APPROVE" | "REJECT";
      trust_tier?: components["schemas"]["TrustTier"];
      notes?: string | null;
    };
    JourneyCreate: {
      asset_id: string;
      origin_name: string;
      destination_name: string;
      origin_lat?: number | null;
      origin_lng?: number | null;
      destination_lat?: number | null;
      destination_lng?: number | null;
      departure_at: string;
      estimated_arrival_at: string;
    };
    JourneyRead: {
      id: string;
      provider_id: string;
      asset_id: string;
      origin_name: string;
      origin_lat: number;
      origin_lng: number;
      destination_name: string;
      destination_lat: number;
      destination_lng: number;
      route_coords: number[][];
      distance_meters: number;
      duration_seconds: number;
      departure_at: string;
      estimated_arrival_at: string;
      status: "SCHEDULED" | "IN_TRANSIT" | "COMPLETED" | "CANCELLED";
      created_at: string;
    };
    CapacityListingCreate: {
      journey_id: string;
      price_per_kg_paise: number;
      volumetric_divisor?: number;
      accepted_categories?: string[];
      excluded_flags?: string[];
      cut_off_at: string;
      offline_occupied_length_mm?: number;
      offline_occupied_weight_grams?: number;
    };
    CapacityListingRead: {
      id: string;
      journey_id: string;
      asset_id: string;
      provider_id: string;
      usable_length_mm: number;
      usable_width_mm: number;
      usable_height_mm: number;
      door_width_mm: number;
      door_height_mm: number;
      clearance_mm: number;
      usable_weight_grams: number;
      allocated_weight_grams: number;
      remaining_weight_grams: number;
      usable_floor_area_mm2: number;
      allocated_floor_area_mm2: number;
      remaining_floor_area_mm2: number;
      price_per_kg_paise: number;
      volumetric_divisor: number;
      accepted_categories: string[];
      excluded_flags: string[];
      cut_off_at: string;
      status: "OPEN" | "FULL" | "CLOSED" | "CANCELLED";
      created_at: string;
    };
    FloorRectRead: {
      id: string;
      allocation_id: string;
      booking_id: string | null;
      allocation_type: "OFFLINE_OCCUPANCY" | "HOLD" | "CONFIRMED";
      label: string;
      x_mm: number;
      y_mm: number;
      length_mm: number;
      width_mm: number;
      used_height_mm: number;
      rotated: boolean;
      is_locked: boolean;
    };
    CapacityLayoutRead: {
      listing_id: string;
      usable_length_mm: number;
      usable_width_mm: number;
      usable_height_mm: number;
      clearance_mm: number;
      effective_length_mm: number;
      effective_width_mm: number;
      rects: components["schemas"]["FloorRectRead"][];
    };
    TruckPresetRead: {
      id: string;
      kind: "TRUCK";
      model_name: string;
      aliases: string[];
      vehicle_type: components["schemas"]["VehicleType"];
      internal_length_mm: number;
      internal_width_mm: number;
      internal_height_mm: number;
      door_width_mm: number;
      door_height_mm: number;
      clearance_mm: number;
      max_payload_grams: number;
    };
    CargoPresetRead: {
      id: string;
      kind: "CARGO";
      model_name: string;
      aliases: string[];
      category: string;
      length_mm: number;
      width_mm: number;
      height_mm: number;
      weight_grams: number;
      is_stackable: boolean;
      can_rotate: boolean;
    };
    CatalogSearchResponse: {
      trucks: components["schemas"]["TruckPresetRead"][];
      cargo: components["schemas"]["CargoPresetRead"][];
    };
    CargoCategory:
      | "GENERAL"
      | "AGRI"
      | "FMCG"
      | "TEXTILES"
      | "INDUSTRIAL"
      | "ELECTRONICS"
      | "AUTOMOTIVE";
    CargoPackageCreate: {
      sku_label: string;
      length_mm: number;
      width_mm: number;
      height_mm: number;
      weight_grams: number;
      quantity: number;
      is_stackable?: boolean;
      can_rotate?: boolean;
      max_stack_layers?: number;
    };
    CargoPackageRead: {
      id: string;
      sku_label: string;
      length_mm: number;
      width_mm: number;
      height_mm: number;
      weight_grams: number;
      quantity: number;
      is_stackable: boolean;
      can_rotate: boolean;
      max_stack_layers: number;
    };
    CargoRequirementCreate: {
      category: components["schemas"]["CargoCategory"];
      handling_flags?: string[];
      pickup_name: string;
      drop_name: string;
      pickup_lat?: number | null;
      pickup_lng?: number | null;
      drop_lat?: number | null;
      drop_lng?: number | null;
      preferred_date_from?: string | null;
      preferred_date_to?: string | null;
      packages: components["schemas"]["CargoPackageCreate"][];
    };
    CargoRequirementRead: {
      id: string;
      trader_id: string;
      category: components["schemas"]["CargoCategory"];
      handling_flags: string[];
      pickup_name: string;
      pickup_lat: number;
      pickup_lng: number;
      drop_name: string;
      drop_lat: number;
      drop_lng: number;
      preferred_date_from: string | null;
      preferred_date_to: string | null;
      total_weight_grams: number;
      total_volume_cm3: number;
      min_footprint_mm2: number;
      created_at: string;
      packages: components["schemas"]["CargoPackageRead"][];
    };
    MatchingSearchRequest: {
      cargo_requirement_id: string;
      pickup_radius_km?: number;
      drop_radius_km?: number;
      sort_by?: "PRICE" | "DEPARTURE" | "DURATION";
    };
    PreviewRectRead: {
      id: string;
      label: string;
      allocation_type: "OFFLINE_OCCUPANCY" | "HOLD" | "CONFIRMED" | "CANDIDATE";
      x_mm: number;
      y_mm: number;
      length_mm: number;
      width_mm: number;
      used_height_mm: number;
      rotated: boolean;
      is_locked: boolean;
    };
    MatchingCandidateRead: {
      listing_id: string;
      journey_id: string;
      provider_id: string;
      provider_name: string;
      trust_tier: components["schemas"]["TrustTier"];
      origin_name: string;
      destination_name: string;
      departure_at: string;
      estimated_arrival_at: string;
      cut_off_at: string;
      distance_meters: number;
      duration_seconds: number;
      remaining_weight_grams: number;
      actual_weight_grams: number;
      volumetric_weight_grams: number;
      chargeable_weight_grams: number;
      price_per_kg_paise: number;
      estimated_price_paise: number;
      used_repack: boolean;
      layout_preview: {
        effective_length_mm: number;
        effective_width_mm: number;
        rects: components["schemas"]["PreviewRectRead"][];
      };
    };
    MatchingSearchResponse: {
      cargo_requirement_id: string;
      stage1_candidates: number;
      matches: components["schemas"]["MatchingCandidateRead"][];
    };
    BookingStatus:
      | "PENDING"
      | "RESERVED"
      | "PAYMENT_PENDING"
      | "CONFIRMED"
      | "LOADED"
      | "IN_TRANSIT"
      | "DELIVERED"
      | "EXPIRED"
      | "CANCELLED"
      | "FAILED"
      | "EXPIRED_REFUND_PENDING"
      | "DISPUTED";
    HoldCreateRequest: {
      listing_id: string;
      cargo_requirement_id: string;
    };
    BookingStatusHistoryRead: {
      id: string;
      from_status: string | null;
      to_status: components["schemas"]["BookingStatus"];
      notes: string | null;
      created_at: string;
    };
    BookingRead: {
      id: string;
      booking_code: string;
      trader_id: string;
      provider_id: string;
      listing_id: string;
      cargo_requirement_id: string;
      status: components["schemas"]["BookingStatus"];
      actual_weight_grams: number;
      chargeable_weight_grams: number;
      total_amount_paise: number;
      hold_expires_at: string | null;
      created_at: string;
      history: components["schemas"]["BookingStatusHistoryRead"][];
    };
    PaymentOrderCreate: {
      booking_id: string;
    };
    PaymentOrderRead: {
      id: string;
      booking_id: string;
      gateway_provider: string;
      gateway_order_id: string;
      amount_paise: number;
      currency: string;
      status: "CREATED" | "PAID" | "FAILED" | "EXPIRED";
      expire_by: string;
      checkout_key: string | null;
    };
    PaymentLedgerRead: {
      id: string;
      booking_id: string;
      entry_type: "ESCROW_CREDIT" | "PLATFORM_FEE" | "PROVIDER_PAYABLE" | "REFUND_DEBIT";
      amount_paise: number;
      reference_id: string;
      notes: string | null;
      created_at: string;
    };
  };
}

export interface paths {
  "/healthz": {
    get: {
      responses: {
        200: { content: { "application/json": { status: string; env: string } } };
      };
    };
  };
  "/api/v1/auth/sync": {
    post: {
      requestBody: {
        content: { "application/json": components["schemas"]["AuthSyncRequest"] };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["AuthSyncResponse"] } };
      };
    };
  };
  "/api/v1/users/me": {
    get: {
      responses: {
        200: { content: { "application/json": components["schemas"]["UserRead"] } };
      };
    };
  };
  "/api/v1/providers/apply": {
    post: {
      requestBody: {
        content: { "application/json": components["schemas"]["ProviderApplyRequest"] };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["ProviderProfileRead"] } };
      };
    };
  };
  "/api/v1/providers/me": {
    get: {
      responses: {
        200: { content: { "application/json": components["schemas"]["ProviderProfileRead"] } };
      };
    };
  };
  "/api/v1/providers/documents/presign": {
    post: {
      requestBody: {
        content: { "application/json": components["schemas"]["DocumentPresignRequest"] };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["DocumentPresignResponse"] } };
      };
    };
  };
  "/api/v1/assets": {
    get: {
      responses: {
        200: { content: { "application/json": components["schemas"]["TransportAssetRead"][] } };
      };
    };
    post: {
      requestBody: {
        content: { "application/json": components["schemas"]["TransportAssetCreate"] };
      };
      responses: {
        201: { content: { "application/json": components["schemas"]["TransportAssetRead"] } };
      };
    };
  };
  "/api/v1/admin/providers/pending": {
    get: {
      responses: {
        200: { content: { "application/json": components["schemas"]["ProviderProfileRead"][] } };
      };
    };
  };
  "/api/v1/admin/providers/{provider_id}/decision": {
    post: {
      parameters: {
        path: { provider_id: string };
      };
      requestBody: {
        content: { "application/json": components["schemas"]["ProviderDecisionRequest"] };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["ProviderProfileRead"] } };
      };
    };
  };
  "/api/v1/journeys": {
    get: {
      responses: {
        200: { content: { "application/json": components["schemas"]["JourneyRead"][] } };
      };
    };
    post: {
      requestBody: {
        content: { "application/json": components["schemas"]["JourneyCreate"] };
      };
      responses: {
        201: { content: { "application/json": components["schemas"]["JourneyRead"] } };
      };
    };
  };
  "/api/v1/capacity-listings": {
    post: {
      requestBody: {
        content: { "application/json": components["schemas"]["CapacityListingCreate"] };
      };
      responses: {
        201: { content: { "application/json": components["schemas"]["CapacityListingRead"] } };
      };
    };
  };
  "/api/v1/capacity-listings/mine": {
    get: {
      responses: {
        200: { content: { "application/json": components["schemas"]["CapacityListingRead"][] } };
      };
    };
  };
  "/api/v1/capacity-listings/{listing_id}": {
    get: {
      parameters: {
        path: { listing_id: string };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["CapacityListingRead"] } };
      };
    };
  };
  "/api/v1/capacity-listings/{listing_id}/layout": {
    get: {
      parameters: {
        path: { listing_id: string };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["CapacityLayoutRead"] } };
      };
    };
  };
  "/api/v1/catalog/presets": {
    get: {
      parameters: {
        query?: {
          q?: string;
          kind?: "TRUCK" | "CARGO";
          limit?: number;
        };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["CatalogSearchResponse"] } };
      };
    };
  };
  "/api/v1/cargo-requirements": {
    get: {
      responses: {
        200: { content: { "application/json": components["schemas"]["CargoRequirementRead"][] } };
      };
    };
    post: {
      requestBody: {
        content: { "application/json": components["schemas"]["CargoRequirementCreate"] };
      };
      responses: {
        201: { content: { "application/json": components["schemas"]["CargoRequirementRead"] } };
      };
    };
  };
  "/api/v1/matching/search": {
    post: {
      requestBody: {
        content: { "application/json": components["schemas"]["MatchingSearchRequest"] };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["MatchingSearchResponse"] } };
      };
    };
  };
  "/api/v1/bookings/holds": {
    post: {
      requestBody: {
        content: { "application/json": components["schemas"]["HoldCreateRequest"] };
      };
      responses: {
        201: { content: { "application/json": components["schemas"]["BookingRead"] } };
      };
    };
  };
  "/api/v1/bookings": {
    get: {
      responses: {
        200: { content: { "application/json": components["schemas"]["BookingRead"][] } };
      };
    };
  };
  "/api/v1/bookings/{booking_id}/cancel": {
    post: {
      parameters: {
        path: { booking_id: string };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["BookingRead"] } };
      };
    };
  };
  "/api/v1/payments/orders": {
    post: {
      requestBody: {
        content: { "application/json": components["schemas"]["PaymentOrderCreate"] };
      };
      responses: {
        201: { content: { "application/json": components["schemas"]["PaymentOrderRead"] } };
      };
    };
  };
  "/api/v1/payments/bookings/{booking_id}/ledger": {
    get: {
      parameters: {
        path: { booking_id: string };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["PaymentLedgerRead"][] } };
      };
    };
  };
}
