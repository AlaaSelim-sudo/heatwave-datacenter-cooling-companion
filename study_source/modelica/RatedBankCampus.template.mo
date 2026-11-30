within HeatwaveTabularChiller;
model RatedBankCampus
  "Separate rated-flow structural probe; no hall/CDU or individual unloading model"
  package Water=Buildings.Media.Water;
  package Air=Buildings.Media.Air;
  parameter Integer powerModel=0 annotation(Evaluate=false);
  parameter String weatherFile="" annotation(Evaluate=false);
  parameter Real bankHeat(unit="W")=60e6 annotation(Evaluate=false);
  parameter Real cp(unit="J/(kg.K)")=4184;
  parameter Real deltaTRated(unit="K")=5;
  parameter Real bankCapacity(unit="W")=24e6;
  parameter Real COPReference=7.14;
  parameter Real mEvaReference=3*bankCapacity/(cp*deltaTRated);
  parameter Real mConReference=3*bankCapacity*(1+1/COPReference)/(cp*deltaTRated);
  parameter Real towerFloor(unit="K")=299.15 annotation(Evaluate=false);
  parameter Real etaCalibration=1 annotation(Evaluate=false);
  parameter Real qTable[:, :]=@Q_TABLE@;
  parameter Real pTable[:, :]=@P_TABLE@;
  Modelica.Blocks.Sources.CombiTimeTable weatherT(
    tableOnFile=true,fileName=weatherFile,tableName="weather",columns={2});
  Modelica.Blocks.Sources.CombiTimeTable weatherRH(
    tableOnFile=true,fileName=weatherFile,tableName="weather",columns={3});
  Modelica.Blocks.Sources.CombiTimeTable weatherP(
    tableOnFile=true,fileName=weatherFile,tableName="weather",columns={4});
  HeatwaveTabularChiller.FullLoadBank chiller[3](
    redeclare each package Medium1=Water,redeclare each package Medium2=Water,
    each sourceDataApproved=true,each tabQEva_flow=qTable,each tabP=pTable,
    each powerModel=powerModel,each etaCalibration=etaCalibration,each bankRatedCooling=bankCapacity,
    each evaporatorHydraulicReference=mEvaReference/3,
    each condenserHydraulicReference=mConReference/3,
    each sourceIdentifier="Carrier30XW-P1012 gross map, mirrored manufacturer edition",
    each electricalBoundary="Gross compressor plus control input; pumps external; all unit input assigned to condenser heat",
    each dp1_nominal=30000,each dp2_nominal=30000,
    each energyDynamics=Modelica.Fluid.Types.Dynamics.SteadyState,
    each allowFlowReversal1=false,each allowFlowReversal2=false);
  Buildings.Fluid.Movers.FlowControlled_m_flow primaryPump(
    redeclare package Medium=Water,m_flow_nominal=mEvaReference,dp_nominal=150000,
    inputType=Buildings.Fluid.Types.InputType.Continuous,use_riseTime=false,
    energyDynamics=Modelica.Fluid.Types.Dynamics.SteadyState);
  Buildings.Fluid.HeatExchangers.HeaterCooler_u heatLoad(
    redeclare package Medium=Water,m_flow_nominal=mEvaReference,
    Q_flow_nominal=bankHeat,dp_nominal=100000,
    energyDynamics=Modelica.Fluid.Types.Dynamics.SteadyState);
  Buildings.Fluid.MixingVolumes.MixingVolume returnTank(
    redeclare package Medium=Water,V=100,nPorts=2,m_flow_nominal=mEvaReference,
    energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,T_start=296.15);
  Buildings.Fluid.Sources.Boundary_pT coldExpansion(
    redeclare package Medium=Water,nPorts=1,p=300000,T=296.15);
  MCSCUSWaterPhysics.EvaporativeTower tower(
    m_flow_nominal=mConReference,UA=4734952.188656473,
    VInitial=75,VTarget=75,VTrip=15,VRestart=30,TInitial=302.15,
    cyclesOfConcentration=4,driftFraction=2e-5);
  Buildings.Fluid.Movers.FlowControlled_m_flow condenserPump(
    redeclare package Medium=Water,m_flow_nominal=mConReference,dp_nominal=100000,
    inputType=Buildings.Fluid.Types.InputType.Continuous,use_riseTime=false,
    energyDynamics=Modelica.Fluid.Types.Dynamics.SteadyState);
  Buildings.Fluid.MixingVolumes.MixingVolume condenserTank(
    redeclare package Medium=Water,V=100,nPorts=2,m_flow_nominal=mConReference,
    energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,T_start=303.15);
  Buildings.Fluid.Sources.Boundary_pT hotExpansion(
    redeclare package Medium=Water,nPorts=1,p=300000,T=303.15);
  Buildings.Utilities.Psychrometrics.TWetBul_TDryBulPhi wetBulb(
    redeclare package Medium=Air);
  Buildings.Controls.Continuous.LimPID towerControl(
    k=.15,Ti=180,yMin=0,yMax=1,reverseActing=false,
    initType=Modelica.Blocks.Types.Init.InitialOutput,y_start=.6);
  output Real z_Model=powerModel;
  output Real z_IT(unit="W")=bankHeat;
  output Real z_UnitPower(unit="W")=sum(chiller.P);
  output Real z_Pumps(unit="W")=primaryPump.P+condenserPump.P;
  output Real z_Fans(unit="W")=tower.PFan;
  output Real z_Cooling(unit="W")=z_UnitPower+z_Pumps+z_Fans;
  output Real z_Facility(unit="W")=bankHeat/.97+z_Cooling;
  output Real z_QEva[3]=-chiller.QEva_flow;
  output Real z_QCon[3]=chiller.QCon_flow;
  output Real z_COP[3]=chiller.COP;
  output Real z_AvailableCapacity[3]=chiller.availableBankHeat_W;
  output Real z_ActiveModuleEquivalent[3]=chiller.activeModuleEquivalent;
  output Real z_SourceModules[3]=chiller.equivalentFullLoadModules;
  output Real z_SourceFullQ[3]=chiller.sourceFullLoadHeat_W;
  output Real z_SourceFullP[3]=chiller.sourceFullLoadPower_W;
  output Real z_SourceTableP[3]=chiller.sourceTabulatedFullLoadPower_W;
  output Real z_SourceCarnotCOP[3]=chiller.sourceCarnotFullLoadCOP;
  output Real z_EtaFit[3]=chiller.etaCarnotFullModule;
  output Real z_TEvaOut[3]=chiller.TEvaLvg;
  output Real z_TConIn[3]=chiller.TConEnt;
  output Real z_TConOut[3]=chiller.TConLvg;
  output Real z_TEvaIn=returnTank.T;
  output Real z_EvaFlow=primaryPump.port_a.m_flow;
  output Real z_ConFlow=condenserPump.port_a.m_flow;
  output Real z_PrimaryPumpHeat=primaryPump.port_a.m_flow*
    (primaryPump.port_b.h_outflow-inStream(primaryPump.port_a.h_outflow));
  output Real z_CondenserPumpHeat=condenserPump.port_a.m_flow*
    (condenserPump.port_b.h_outflow-inStream(condenserPump.port_a.h_outflow));
  output Real z_PumpAmbientHeat=z_Pumps-z_PrimaryPumpHeat-z_CondenserPumpHeat;
  output Real z_Outdoor=weatherT.y[1];
  output Real z_RH=weatherRH.y[1];
  output Real z_Pressure=weatherP.y[1];
  output Real z_WetBulb=wetBulb.TWetBul;
  output Real z_TowerTarget=max(towerFloor,wetBulb.TWetBul+5);
  output Real z_TowerSpeed=towerControl.y;
  output Real z_WetEnabled=if tower.wetEnabled then 1 else 0;
  output Real z_BasinVolume=tower.core.M/997;
  output Real z_BasinTemperature=tower.core.TBasin;
  output Real z_StoredEnergy=returnTank.U+condenserTank.U+tower.core.U;
  output Real z_EvapRate=tower.core.mEvap;
  output Real z_DriftRate=tower.core.mDrift;
  output Real z_BlowRate=tower.core.mBlow;
  output Real z_MakeupRate=tower.core.mMakeup;
  output Real z_QAir=tower.core.QAir;
  output Real z_HMakeup=tower.core.HMakeup;
  output Real z_HLiquidLoss=tower.core.HLossLiquid;
  output Real z_ECooling(start=0,fixed=true);
  output Real z_EUnit(start=0,fixed=true);
  output Real z_EPumps(start=0,fixed=true);
  output Real z_EFans(start=0,fixed=true);
  output Real z_EIT(start=0,fixed=true);
  output Real z_EFacility(start=0,fixed=true);
  output Real z_ERejected(start=0,fixed=true);
  output Real z_EMakeup(start=0,fixed=true);
  output Real z_EEvap(start=0,fixed=true);
  output Real z_EDrift(start=0,fixed=true);
  output Real z_EBlow(start=0,fixed=true);
  output Real z_PrimaryPumpPower=primaryPump.P;
  output Real z_CondenserPumpPower=condenserPump.P;
  output Real z_BasinMass=tower.core.M;
  output Real z_DryAirFlow=tower.core.mDryAir;
  output Real z_AirInHumidityRatio=tower.core.wIn;
  output Real z_AirInEnthalpy=MCSCUSWaterPhysics.airEnthalpy(z_Outdoor,tower.core.wIn);
  output Real z_EffectiveTransferTemperature=tower.core.TEffective;
  output Real z_EffectiveSaturatedHumidityRatio=tower.core.wSatEffective;
  output Real z_TowerUAEffective=tower.core.UAEffective;
  output Real z_TowerNTU=tower.core.NTU;
  output Real z_TowerEffectiveness=tower.core.effectiveness;
  output Real z_QLoop=tower.core.QLoop;
  output Real z_TowerIn=tower.core.TIn;
  output Real z_FloorActive=if z_WetBulb+5<=towerFloor then 1 else 0;
  output Real z_FanSaturated=if z_TowerSpeed>=1-1e-8 then 1 else 0;
  output Real z_CapacitySaturated=if max(z_QEva./z_AvailableCapacity)>=1-1e-6 then 1 else 0;
  output Real z_RequestedWaterCooling_W=z_EvaFlow*cp*max(z_TEvaIn-291.15,0);
  output Real z_RequiredBoundaryCooling_W=bankHeat+z_PrimaryPumpHeat;
  output Real z_ServedCooling_W=sum(z_QEva);
  output Real z_UnmetCooling_W=max(0,z_RequestedWaterCooling_W-z_ServedCooling_W);
  output Real z_TargetViolation=if max(abs(z_TEvaOut-fill(291.15,3)))>1e-4 then 1 else 0;
  output Real z_EPrimaryPump(start=0,fixed=true);
  output Real z_ECondenserPump(start=0,fixed=true);
  output Real z_IFloorActive(start=0,fixed=true);
  output Real z_IFanSaturated(start=0,fixed=true);
  output Real z_ICapacitySaturated(start=0,fixed=true);
  output Real z_ITargetViolation(start=0,fixed=true);
  output Real z_EUnmet(start=0,fixed=true);
  output Real z_EServedCooling(start=0,fixed=true);
  output Real z_ERequestedCooling(start=0,fixed=true);
  parameter Real outputMarkerPeriod=60 annotation(Evaluate=false);
  output Integer z_PriceBoundaryMarker(start=0,fixed=true);
equation
  when sample(0,outputMarkerPeriod) then
    z_PriceBoundaryMarker=pre(z_PriceBoundaryMarker)+1;
  end when;
  for i in 1:3 loop
    chiller[i].on=tower.wetEnabled;
    chiller[i].TSet=291.15;
    connect(returnTank.ports[2],chiller[i].port_a2);
    connect(chiller[i].port_b2,primaryPump.port_a);
    connect(condenserTank.ports[2],chiller[i].port_a1);
    connect(chiller[i].port_b1,tower.port_a);
  end for;
  connect(primaryPump.port_b,heatLoad.port_a);
  connect(heatLoad.port_b,returnTank.ports[1]);
  connect(coldExpansion.ports[1],returnTank.ports[1]);
  heatLoad.u=1;
  // Algebraically reduced rated-flow law for the fixed60MWcold-load boundary.
  // This removes the circular Qeva/flow initialization while retaining pump heat.
  // Equality to sum(QEva)/(cp5K) is checked from all accepted native states.
  primaryPump.m_flow_in=if tower.wetEnabled then (bankHeat+z_PrimaryPumpHeat)/(cp*deltaTRated) else 1e-3;
  connect(tower.port_b,condenserPump.port_a);
  connect(condenserPump.port_b,condenserTank.ports[1]);
  connect(hotExpansion.ports[1],condenserTank.ports[1]);
  condenserPump.m_flow_in=if tower.wetEnabled then sum(z_QCon)/(cp*deltaTRated) else 1e-3;
  wetBulb.TDryBul=weatherT.y[1];wetBulb.phi=weatherRH.y[1];wetBulb.p=weatherP.y[1];
  tower.dryBulb=weatherT.y[1];tower.humidity=weatherRH.y[1];tower.pressure=weatherP.y[1];
  tower.makeupCap=100;
  towerControl.u_s=z_TowerTarget;towerControl.u_m=tower.TLvg;tower.y=towerControl.y;
  der(z_ECooling)=z_Cooling;
  der(z_EUnit)=z_UnitPower;der(z_EPumps)=z_Pumps;der(z_EFans)=z_Fans;
  der(z_EIT)=z_IT;der(z_EFacility)=z_Facility;
  der(z_ERejected)=z_QAir+z_HLiquidLoss-z_HMakeup+z_Fans+z_PumpAmbientHeat;
  der(z_EMakeup)=z_MakeupRate;der(z_EEvap)=z_EvapRate;
  der(z_EDrift)=z_DriftRate;der(z_EBlow)=z_BlowRate;
  der(z_EPrimaryPump)=z_PrimaryPumpPower;
  der(z_ECondenserPump)=z_CondenserPumpPower;
  der(z_IFloorActive)=z_FloorActive;
  der(z_IFanSaturated)=z_FanSaturated;
  der(z_ICapacitySaturated)=z_CapacitySaturated;
  der(z_ITargetViolation)=z_TargetViolation;
  der(z_EUnmet)=z_UnmetCooling_W;
  der(z_EServedCooling)=z_ServedCooling_W;
  der(z_ERequestedCooling)=z_RequestedWaterCooling_W;
end RatedBankCampus;
