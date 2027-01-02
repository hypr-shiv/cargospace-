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
      switch_role?: boolean;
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
    AssignDriverRequest: {
      driver_identifier?: string | null;
      driver_user_id?: string | null;
    };
    JourneyRead: {
      id: string;
      provider_id: string;
      asset_id: string;
      driver_user_id?: string | null;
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
        effective_height_mm?: number;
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
      lr_object_key?: string | null;
      created_at: string;
      history: components["schemas"]["BookingStatusHistoryRead"][];
    };
    BookingLrResponse: {
      booking_id: string;
      booking_code: string;
      qr_payload: string;
      lr_object_key: string;
      download_url: string | null;
      pdf_path: string;
    };
    PaymentOrderCreate: {
      booking_id: string;
    };
    SandboxConfirmRequest: {
      booking_id: string;
    };
    WebhookAckResponse: {
      status: string;
      booking_id?: string | null;
      booking_status?: string | null;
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
      entry_type:
        | "ESCROW_CREDIT"
        | "PLATFORM_FEE"
        | "PROVIDER_PAYABLE"
        | "REFUND_DEBIT"
        | "SETTLEMENT_RELEASE";
      amount_paise: number;
      reference_id: string;
      notes: string | null;
      created_at: string;
    };
    MilestoneType:
      | "LOADED"
      | "DISPATCHED"
      | "IN_TRANSIT"
      | "CHECKPOINT"
      | "ARRIVED_HUB"
      | "OUT_FOR_DELIVERY"
      | "DELIVERED";
    DisputeStatus:
      | "OPEN"
      | "UNDER_REVIEW"
      | "RESOLVED_REFUND"
      | "RESOLVED_RELEASE"
      | "REJECTED";
    DriverMediaPresignRequest: {
      media_type: "PICKUP_PHOTO" | "POD_PHOTO";
      booking_id: string;
      file_name: string;
      content_type?: "image/jpeg" | "image/png" | "image/webp";
    };
    DriverMediaPresignResponse: {
      upload_url: string;
      object_key: string;
      expires_in_seconds: number;
    };
    DriverJourneySummary: {
      journey_id: string;
      origin_name: string;
      destination_name: string;
      departure_at: string;
      estimated_arrival_at: string;
      status: "SCHEDULED" | "IN_TRANSIT" | "COMPLETED" | "CANCELLED";
      vehicle_registration: string;
      vehicle_type: string;
      active_booking_count: number;
    };
    DriverFloorSlot: {
      label: string;
      x_mm: number;
      y_mm: number;
      length_mm: number;
      width_mm: number;
      rotated: boolean;
      is_locked: boolean;
    };
    DriverPackageItem: {
      sku_label: string;
      quantity: number;
      length_mm: number;
      width_mm: number;
      height_mm: number;
      weight_grams: number;
      is_stackable: boolean;
    };
    DriverManifestBooking: {
      booking_id: string;
      booking_code: string;
      status: components["schemas"]["BookingStatus"];
      pickup_name: string;
      drop_name: string;
      cargo_category: string;
      actual_weight_grams: number;
      chargeable_weight_grams: number;
      pickup_verified: boolean;
      pod_verified: boolean;
      packages: components["schemas"]["DriverPackageItem"][];
      floor_slots: components["schemas"]["DriverFloorSlot"][];
    };
    DriverJourneyManifest: {
      journey_id: string;
      origin_name: string;
      destination_name: string;
      departure_at: string;
      estimated_arrival_at: string;
      status: "SCHEDULED" | "IN_TRANSIT" | "COMPLETED" | "CANCELLED";
      vehicle_registration: string;
      vehicle_type: string;
      usable_length_mm: number;
      usable_width_mm: number;
      usable_height_mm: number;
      bookings: components["schemas"]["DriverManifestBooking"][];
    };
    PickupVerifyRequest: {
      qr_code: string;
      actual_weight_grams: number;
      photo_keys?: string[];
      notes?: string | null;
    };
    PickupVerificationRead: {
      id: string;
      booking_id: string;
      driver_user_id: string;
      qr_scanned_code: string;
      booked_weight_grams: number;
      actual_weight_grams: number;
      weight_variance_pct: number;
      tolerance_exceeded: boolean;
      photo_keys: string[];
      photo_urls?: string[];
      notes: string | null;
      verified_at: string;
    };
    MilestoneCreateRequest: {
      milestone_type: components["schemas"]["MilestoneType"];
      location_name: string;
      lat?: number | null;
      lng?: number | null;
      notes?: string | null;
    };
    ShipmentMilestoneRead: {
      id: string;
      booking_id: string;
      milestone_type: components["schemas"]["MilestoneType"];
      location_name: string;
      lat: number | null;
      lng: number | null;
      notes: string | null;
      recorded_at: string;
    };
    PodSendOtpRequest: {
      recipient_name?: string | null;
      recipient_phone?: string | null;
    };
    PodOtpSentResponse: {
      booking_id: string;
      masked_contact: string;
      expires_at: string;
      dev_otp_preview?: string | null;
    };
    PodVerifyRequest: {
      otp_code: string;
      recipient_name?: string | null;
      pod_photo_keys?: string[];
      notes?: string | null;
    };
    DeliveryProofRead: {
      id: string;
      booking_id: string;
      recipient_name: string;
      otp_sent_at: string;
      otp_expires_at: string;
      verified_at: string | null;
      pod_photo_keys: string[];
      pod_photo_urls?: string[];
      notes: string | null;
    };
    ShipmentTrackingRead: {
      booking_id: string;
      booking_code: string;
      status: components["schemas"]["BookingStatus"];
      origin_name: string;
      destination_name: string;
      vehicle_registration: string;
      lr_available: boolean;
      pickup_verification?: components["schemas"]["PickupVerificationRead"] | null;
      milestones: components["schemas"]["ShipmentMilestoneRead"][];
      delivery_proof?: components["schemas"]["DeliveryProofRead"] | null;
      settlement_status?: string | null;
    };
    MessageCreateRequest: {
      body: string;
      attachment_key?: string | null;
    };
    MessageRead: {
      id: string;
      booking_id: string;
      sender_user_id: string;
      sender_role: string;
      body: string;
      attachment_key: string | null;
      created_at: string;
    };
    ReviewCreateRequest: {
      rating: number;
      comment?: string | null;
    };
    ReviewRead: {
      id: string;
      booking_id: string;
      trader_id: string;
      provider_id: string;
      rating: number;
      comment: string | null;
      created_at: string;
    };
    DisputeCreateRequest: {
      reason: string;
      description: string;
      evidence_keys?: string[];
    };
    DisputeResolveRequest: {
      resolution: "REFUND_TRADER" | "RELEASE_PROVIDER" | "REJECT";
      refund_amount_paise?: number | null;
      resolution_notes: string;
    };
    DisputeRead: {
      id: string;
      booking_id: string;
      opened_by_user_id: string;
      reason: string;
      description: string;
      evidence_keys: string[];
      status: components["schemas"]["DisputeStatus"];
      resolution_notes: string | null;
      refund_amount_paise: number | null;
      resolved_by_admin_id: string | null;
      created_at: string;
      resolved_at: string | null;
    };
    EwayBillValidateRequest: {
      declared_value_paise: number;
      eway_bill_number?: string | null;
    };
    EwayBillValidateResponse: {
      booking_id: string;
      required: boolean;
      valid: boolean;
      eway_bill_number: string | null;
      message: string;
    };
    InsuranceQuoteRequest: {
      declared_value_paise: number;
    };
    InsuranceQuoteResponse: {
      booking_id: string;
      provider_name: string;
      declared_value_paise: number;
      premium_paise: number;
      coverage_paise: number;
      policy_reference: string | null;
    };
    SettlementRecordRead: {
      id: string;
      booking_id: string;
      provider_id: string;
      gross_amount_paise: number;
      platform_fee_paise: number;
      net_payout_paise: number;
      status: string;
      scheduled_for: string;
      released_at: string | null;
      payout_reference: string | null;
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
  "/api/v1/payments/sandbox/confirm": {
    post: {
      requestBody: {
        content: { "application/json": components["schemas"]["SandboxConfirmRequest"] };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["WebhookAckResponse"] } };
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
  "/api/v1/journeys/{journey_id}/assign-driver": {
    post: {
      parameters: {
        path: { journey_id: string };
      };
      requestBody: {
        content: { "application/json": components["schemas"]["AssignDriverRequest"] };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["JourneyRead"] } };
      };
    };
  };
  "/api/v1/bookings/{booking_id}/lr": {
    get: {
      parameters: {
        path: { booking_id: string };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["BookingLrResponse"] } };
      };
    };
  };
  "/api/v1/driver/journeys": {
    get: {
      responses: {
        200: { content: { "application/json": components["schemas"]["DriverJourneySummary"][] } };
      };
    };
  };
  "/api/v1/driver/journeys/{journey_id}/manifest": {
    get: {
      parameters: {
        path: { journey_id: string };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["DriverJourneyManifest"] } };
      };
    };
  };
  "/api/v1/driver/media/presign": {
    post: {
      requestBody: {
        content: { "application/json": components["schemas"]["DriverMediaPresignRequest"] };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["DriverMediaPresignResponse"] } };
      };
    };
  };
  "/api/v1/driver/bookings/{booking_id}/pickup-verify": {
    post: {
      parameters: {
        path: { booking_id: string };
      };
      requestBody: {
        content: { "application/json": components["schemas"]["PickupVerifyRequest"] };
      };
      responses: {
        201: { content: { "application/json": components["schemas"]["PickupVerificationRead"] } };
      };
    };
  };
  "/api/v1/shipments/{booking_id}/milestones": {
    post: {
      parameters: {
        path: { booking_id: string };
      };
      requestBody: {
        content: { "application/json": components["schemas"]["MilestoneCreateRequest"] };
      };
      responses: {
        201: { content: { "application/json": components["schemas"]["ShipmentMilestoneRead"] } };
      };
    };
  };
  "/api/v1/shipments/{booking_id}/pod/send-otp": {
    post: {
      parameters: {
        path: { booking_id: string };
      };
      requestBody: {
        content: { "application/json": components["schemas"]["PodSendOtpRequest"] };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["PodOtpSentResponse"] } };
      };
    };
  };
  "/api/v1/shipments/{booking_id}/pod/verify": {
    post: {
      parameters: {
        path: { booking_id: string };
      };
      requestBody: {
        content: { "application/json": components["schemas"]["PodVerifyRequest"] };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["DeliveryProofRead"] } };
      };
    };
  };
  "/api/v1/shipments/{booking_id}/tracking": {
    get: {
      parameters: {
        path: { booking_id: string };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["ShipmentTrackingRead"] } };
      };
    };
  };
  "/api/v1/bookings/{booking_id}/messages": {
    get: {
      parameters: {
        path: { booking_id: string };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["MessageRead"][] } };
      };
    };
    post: {
      parameters: {
        path: { booking_id: string };
      };
      requestBody: {
        content: { "application/json": components["schemas"]["MessageCreateRequest"] };
      };
      responses: {
        201: { content: { "application/json": components["schemas"]["MessageRead"] } };
      };
    };
  };
  "/api/v1/bookings/{booking_id}/reviews": {
    post: {
      parameters: {
        path: { booking_id: string };
      };
      requestBody: {
        content: { "application/json": components["schemas"]["ReviewCreateRequest"] };
      };
      responses: {
        201: { content: { "application/json": components["schemas"]["ReviewRead"] } };
      };
    };
  };
  "/api/v1/providers/{provider_id}/reviews": {
    get: {
      parameters: {
        path: { provider_id: string };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["ReviewRead"][] } };
      };
    };
  };
  "/api/v1/bookings/{booking_id}/disputes": {
    get: {
      parameters: {
        path: { booking_id: string };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["DisputeRead"][] } };
      };
    };
    post: {
      parameters: {
        path: { booking_id: string };
      };
      requestBody: {
        content: { "application/json": components["schemas"]["DisputeCreateRequest"] };
      };
      responses: {
        201: { content: { "application/json": components["schemas"]["DisputeRead"] } };
      };
    };
  };
  "/api/v1/admin/disputes": {
    get: {
      responses: {
        200: { content: { "application/json": components["schemas"]["DisputeRead"][] } };
      };
    };
  };
  "/api/v1/admin/disputes/{dispute_id}/resolve": {
    post: {
      parameters: {
        path: { dispute_id: string };
      };
      requestBody: {
        content: { "application/json": components["schemas"]["DisputeResolveRequest"] };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["DisputeRead"] } };
      };
    };
  };
  "/api/v1/bookings/{booking_id}/eway-bill/validate": {
    post: {
      parameters: {
        path: { booking_id: string };
      };
      requestBody: {
        content: { "application/json": components["schemas"]["EwayBillValidateRequest"] };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["EwayBillValidateResponse"] } };
      };
    };
  };
  "/api/v1/bookings/{booking_id}/insurance-quote": {
    post: {
      parameters: {
        path: { booking_id: string };
      };
      requestBody: {
        content: { "application/json": components["schemas"]["InsuranceQuoteRequest"] };
      };
      responses: {
        200: { content: { "application/json": components["schemas"]["InsuranceQuoteResponse"] } };
      };
    };
  };
  "/api/v1/admin/settlements": {
    get: {
      responses: {
        200: { content: { "application/json": components["schemas"]["SettlementRecordRead"][] } };
      };
    };
  };
  "/api/v1/admin/settlements/process-due": {
    post: {
      responses: {
        200: { content: { "application/json": components["schemas"]["SettlementRecordRead"][] } };
      };
    };
  };
}
