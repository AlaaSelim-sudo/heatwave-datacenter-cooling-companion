within ;
package HeatwaveTabularChiller
  "Unexecuted scaffold: native full-load map with ideal module-bank dispatch"

  function boundedBilinear
    "Rows are evaporator leaving K; columns are condenser entering K"
    input Real table[:, :];
    input Real TEvaOut(unit="K");
    input Real TConIn(unit="K");
    output Real value;
  protected
    Integer i;
    Integer j;
    Integer nr=size(table, 1);
    Integer nc=size(table, 2);
    Real xe;
    Real xc;
    Real a;
    Real b;
  algorithm
    assert(nr >= 3 and nc >= 3, "At least two temperatures per axis are required");
    assert(TEvaOut >= table[2,1]-1e-4 and TEvaOut <= table[nr,1]+1e-4,
      "Evaporator leaving temperature outside declared table; no extrapolation");
    assert(TConIn >= table[1,2]-1e-4 and TConIn <= table[1,nc]+1e-4,
      "Condenser entering temperature outside declared table; no extrapolation");
    // Clamp only predeclared <=1e-4K endpoint numerical roundoff.
    xe:=min(table[nr,1], max(table[2,1], TEvaOut));
    xc:=min(table[1,nc], max(table[1,2], TConIn));
    i:=2;
    while i < nr-1 and xe > table[i+1,1] loop
      i:=i+1;
    end while;
    j:=2;
    while j < nc-1 and xc > table[1,j+1] loop
      j:=j+1;
    end while;
    a:=(xe-table[i,1])/(table[i+1,1]-table[i,1]);
    b:=(xc-table[1,j])/(table[1,j+1]-table[1,j]);
    value:=(1-a)*(1-b)*table[i,j]+a*(1-b)*table[i+1,j]
      +(1-a)*b*table[i,j+1]+a*b*table[i+1,j+1];
  end boundedBilinear;

  model FullLoadBank
    "Coupled native chiller: declared full-load modules, continuously averaged duty"
    parameter Boolean sourceDataApproved=false
      "False prevents execution until source/boundary and study protocol are approved";
    parameter Real tabQEva_flow[:, :]
      "Negative full-load evaporator heat W, first row/column temperatures K";
    parameter Real tabP[:, :]
      "Positive full-load electrical input W at precisely the same source conditions";
    parameter Modelica.Units.SI.Temperature TEvaReference=291.15;
    parameter Modelica.Units.SI.Temperature TConEnteringReference=303.15;
    parameter Modelica.Units.SI.HeatFlowRate bankRatedCooling=24e6;
    parameter Modelica.Units.SI.MassFlowRate evaporatorHydraulicReference
      "Caller must select and document hydronic normalization; not inferred from catalog power";
    parameter Modelica.Units.SI.MassFlowRate condenserHydraulicReference
      "Caller must select and document hydronic normalization; not inferred from catalog power";
    parameter String sourceIdentifier="UNAPPROVED";
    parameter String electricalBoundary="UNAPPROVED: net/gross/unit/compressor boundary must be resolved";
    parameter Integer powerModel(min=0,max=1)=0
      "0=source full-load power table; 1=one-point-fitted full-module Carnot power";
    parameter Modelica.Units.SI.TemperatureDifference sourceWaterTemperatureRise=5
      "Both comparison branches use the source-rated water temperature difference";
    parameter Modelica.Units.SI.TemperatureDifference evaporatorApproach=2;
    parameter Modelica.Units.SI.TemperatureDifference condenserApproach=2;
    parameter Real etaCalibration=1 annotation(Evaluate=false);
    final parameter Real sourceQReference=-boundedBilinear(
      table=tabQEva_flow, TEvaOut=TEvaReference, TConIn=TConEnteringReference);
    final parameter Real sourcePReference=boundedBilinear(
      table=tabP, TEvaOut=TEvaReference, TConIn=TConEnteringReference);
    final parameter Real equivalentFullLoadModules=bankRatedCooling/sourceQReference;
    final parameter Real etaCarnotFullModule=etaCalibration*(sourceQReference/sourcePReference)*
      (TConEnteringReference+sourceWaterTemperatureRise+condenserApproach-
       (TEvaReference-evaporatorApproach))/(TEvaReference-evaporatorApproach)
      "Fits source unit electrical input only at the declared nominal point";

    extends Buildings.Fluid.Chillers.BaseClasses.PartialElectric(
      final QEva_flow_nominal=-bankRatedCooling,
      final COP_nominal=sourceQReference/sourcePReference,
      final TEvaLvg_nominal=TEvaReference,
      T1_start=TConEnteringReference+sourceWaterTemperatureRise,
      T2_start=TEvaReference,
      final mEva_flow_nominal=evaporatorHydraulicReference,
      final mCon_flow_nominal=condenserHydraulicReference,
      final PLRMin=1e-4,
      final PLRMinUnl=1e-4,
      final PLRMax=1,
      final etaMotor=1);

    output Real sourceFullLoadHeat_W;
    output Real sourceFullLoadPower_W;
    output Real sourceTabulatedFullLoadPower_W;
    output Real sourceCarnotFullLoadCOP;
    output Real sourceFullLoadCOP;
    output Real availableBankHeat_W;
    output Real activeModuleEquivalent;
    output Real sourceEvaporatorLeaving_K=TEvaLvg;
    output Real sourceCondenserEntering_K=TConEnt;
    output Real sourceElectricalPower_W=P;
  initial equation
    assert(sourceDataApproved,
      "Scaffold only: no run is authorized by this unapproved source/protocol flag");
    assert(sourceQReference > 0 and sourcePReference > 0,
      "Reference capacity and electrical input must be positive");
    assert(size(tabQEva_flow,1)==size(tabP,1) and size(tabQEva_flow,2)==size(tabP,2),
      "Capacity and power table dimensions must match");
    for i in 2:size(tabQEva_flow,1) loop
      assert(abs(tabQEva_flow[i,1]-tabP[i,1])<1e-10,"Temperature row axes must match");
      for j in 2:size(tabQEva_flow,2) loop
        assert(tabQEva_flow[i,j] < 0 and tabP[i,j] > 0,
          "Missing/nonpositive source conditions cannot be silently imputed");
      end for;
    end for;
    for j in 2:size(tabQEva_flow,2) loop
      assert(abs(tabQEva_flow[1,j]-tabP[1,j])<1e-10,"Temperature column axes must match");
    end for;
  equation
    sourceFullLoadHeat_W=-boundedBilinear(
      table=tabQEva_flow, TEvaOut=TEvaLvg, TConIn=TConEnt);
    sourceTabulatedFullLoadPower_W=boundedBilinear(
      table=tabP, TEvaOut=TEvaLvg, TConIn=TConEnt);
    sourceCarnotFullLoadCOP=etaCarnotFullModule*(TEvaLvg-evaporatorApproach)/
      (TConLvg+condenserApproach-(TEvaLvg-evaporatorApproach));
    sourceFullLoadPower_W=if powerModel==0 then sourceTabulatedFullLoadPower_W
      else sourceFullLoadHeat_W/sourceCarnotFullLoadCOP;
    sourceFullLoadCOP=sourceFullLoadHeat_W/sourceFullLoadPower_W;
    availableBankHeat_W=equivalentFullLoadModules*sourceFullLoadHeat_W;
    activeModuleEquivalent=equivalentFullLoadModules*PLR1;
    // PartialElectric supplies the native TSet heat request, temperature-dependent
    // capacity limit, fluid enthalpy balances, condenser heat and electrical input.
    // These definitions make P=modules*P_full*duty, not a fitted unloading curve.
    capFunT=if on then sourceFullLoadHeat_W/sourceQReference else 0;
    EIRFunT=if on then (sourceFullLoadPower_W/sourcePReference)
      /(sourceFullLoadHeat_W/sourceQReference) else 0;
    EIRFunPLR=if on then PLR2 else 0;
    annotation(Documentation(info="<html><p>Unexecuted generic scaffold. The ideal
    bank consists of source-rated full-load modules. Fractional active-module
    equivalents represent dispatch/time averaging without extra start/stop losses.
    No individual-machine part-load efficiency is inferred. The model must retain
    its actual source water-flow, fouling and electrical-boundary limitations.
    No campus calibration or field validation is claimed.</p></html>"));
  end FullLoadBank;
end HeatwaveTabularChiller;
