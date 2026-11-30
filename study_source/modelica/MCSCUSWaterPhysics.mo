within ;
package MCSCUSWaterPhysics "Separate physical evaporation and low-water safety-interlock twin"
 // Isolated derivative of frozen MCSCUSOperational.mo; original sources/runtimes remain unchanged.
 // This version REPLACES the tower with moist-air heat/mass transfer and a physical basin.
 // Makeup scarcity triggers an explicit wet-operation/chiller interlock; no cavitation or equipment-damage claim.
 // Generic hall/CDU/chiller components are retained; new tower assumptions are documented below.
 package Water=Buildings.Media.Water;
 package Air=Buildings.Media.Air;
  /* Buildings14 derived-class provenance. Source hashes are retained in config/operational_library_provenance.json.
Modelica Buildings Library. Copyright (c) 1998-2026
Modelica Association,
International Building Performance Simulation Association (IBPSA),
The Regents of the University of California, through Lawrence Berkeley National Laboratory
(subject to receipt of any required approvals from the U.S. Dept. of Energy) and
contributors.
All rights reserved.


NOTICE.  This Software was developed under funding from the U.S. Department of Energy and
the U.S. Government consequently retains certain rights.
As such, the U.S. Government has been granted for itself and others acting on its behalf
a paid-up, nonexclusive, irrevocable, worldwide license in the Software
to reproduce, distribute copies to the public, prepare derivative works, and
perform publicly and display publicly, and to permit other to do so.


Redistribution and use in source and binary forms, with or without modification,
are permitted provided that the following conditions are met:



Redistributions of source code must retain the above copyright notice,
this list of conditions and the following disclaimer.


Redistributions in binary form must reproduce the above copyright notice,
this list of conditions and the following disclaimer
in the documentation and/or other materials provided with the distribution.


Neither the names of the Modelica Association,
International Building Performance Simulation Association (IBPSA),
the University of California,
Lawrence Berkeley National Laboratory,
U.S. Dept. of Energy,
nor the names of its contributors
may be used to endorse or promote products derived from this software
without specific prior written permission.



THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND
ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO,
THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED.
IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS
BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
(INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION)
HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT,
STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING
IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.


You are under no obligation whatsoever to provide any bug fixes, patches,
or upgrades to the features, functionality or performance of the source code
("Enhancements") to anyone; however, if you choose to make your Enhancements
available either publicly, or directly to Lawrence Berkeley National
Laboratory, without imposing a separate written license agreement for such
Enhancements, then you hereby grant the following license: a non-exclusive,
royalty-free perpetual license to install, use, modify, prepare derivative
works, incorporate into other computer software, distribute, and sublicense
such enhancements or derivative works thereof, in binary and source code form.


Note: The license is a revised 3 clause BSD license with an ADDED paragraph
at the end that makes it easy to accept improvements.
  */
  model FixedStructureTemperatureTwoPort "Native positive-tau, transferHeat=false sensor branch with runtime time constant"
    extends Buildings.Fluid.Sensors.BaseClasses.PartialFlowSensor;
    parameter Real tau(unit="s",min=1e-3)=1 annotation(Evaluate=false);
    parameter Modelica.Blocks.Types.Init initType=Modelica.Blocks.Types.Init.InitialState annotation(Evaluate=true);
    parameter Modelica.Units.SI.Temperature T_start=Medium.T_default;
    Modelica.Blocks.Interfaces.RealOutput T(final quantity="ThermodynamicTemperature",final unit="K",displayUnit="degC",min=0,start=T_start,nominal=300);
  protected
    Real mNor_flow;Real k;
    Medium.Temperature TMed(start=T_start);
    Medium.Temperature T_a_inflow;Medium.Temperature T_b_inflow;
  initial equation
    if initType==Modelica.Blocks.Types.Init.SteadyState then
      der(T)=0;
    elseif initType==Modelica.Blocks.Types.Init.InitialState or initType==Modelica.Blocks.Types.Init.InitialOutput then
      T=T_start;
    end if;
  equation
    // Exact active equations of Buildings14 PartialDynamicFlowSensor and TemperatureTwoPort.
    // The positive-tau dynamic branch is fixed, with the inherited default transferHeat=false.
    mNor_flow=port_a.m_flow/m_flow_nominal;
    k=Modelica.Fluid.Utilities.regStep(x=port_a.m_flow,y1=mNor_flow,y2=-mNor_flow,x_small=m_flow_small);
    if allowFlowReversal then
      T_a_inflow=Medium.temperature(state=Medium.setState_phX(p=port_b.p,h=port_b.h_outflow,X=port_b.Xi_outflow));
      T_b_inflow=Medium.temperature(state=Medium.setState_phX(p=port_a.p,h=port_a.h_outflow,X=port_a.Xi_outflow));
      TMed=Modelica.Fluid.Utilities.regStep(x=port_a.m_flow,y1=T_a_inflow,y2=T_b_inflow,x_small=m_flow_small);
    else
      TMed=Medium.temperature(state=Medium.setState_phX(p=port_b.p,h=port_b.h_outflow,X=port_b.Xi_outflow));
      T_a_inflow=TMed;T_b_inflow=TMed;
    end if;
    der(T)=(TMed-T)*k/tau;
    assert(tau>=1e-3,"Operational sensor tau must remain positive; its structural dynamic branch is fixed.");
  end FixedStructureTemperatureTwoPort;

  model OperationalCDUBase "Buildings14 CDU connection shell; fixed-structure positive-lag sensor"
    extends Buildings.Fluid.DataCenters.CDUs.BaseClasses.PartialFourPortInterface(
      final mPla_flow_nominal=dat.mPla_flow_nominal,
      final mRac_flow_nominal=dat.mRac_flow_nominal);
  
    parameter Buildings.Fluid.DataCenters.CDUs.LiquidToLiquid.Data.Generic_epsNTU dat
      "Data record for performance characterization"
      annotation (Placement(transformation(extent={{20,80},{40,100}})));
  
    parameter Boolean checkMedia=true
      "Set to false to disable media consistency check"
      annotation(Dialog(tab="Advanced", group="Diagnostics"));
  
    // Flow resistance parameters
    parameter Boolean computeFlowResistancePla=true
      "=true, compute flow resistance. Set to false to assume no friction"
      annotation (Evaluate=true, Dialog(tab="Flow resistance", group="Medium 1"));
    parameter Boolean from_dpPla=false
      "= true, use m_flow = f(dp) else dp = f(m_flow)"
      annotation (Evaluate=true, Dialog(enable=computeFlowResistancePla,
                  tab="Flow resistance", group="Medium 1"));
  
    parameter Boolean linearizeFlowResistancePla=false
      "= true, use linear relation between m_flow and dp for any flow rate"
      annotation(Dialog(enable=computeFlowResistancePla,
                 tab="Flow resistance", group="Medium 1"));
    parameter Boolean computeFlowResistanceRac=true
      "=true, compute flow resistance. Set to false to assume no friction"
      annotation (Evaluate=true, Dialog(tab="Flow resistance", group="Medium 2"));
  
    parameter Boolean from_dpRac=false
      "= true, use m_flow = f(dp) else dp = f(m_flow)"
      annotation (Evaluate=true, Dialog(enable=computeFlowResistanceRac,
                  tab="Flow resistance", group="Medium 2"));
  
    parameter Boolean linearizeFlowResistanceRac=false
      "= true, use linear relation between m_flow and dp for any flow rate"
      annotation(Dialog(enable=computeFlowResistanceRac,
        tab="Flow resistance", group="Medium 2"));
  
    // Valve
    parameter Boolean use_strokeTime=true
      "Set to true to continuously open and close valve using strokeTime from instance dat"
      annotation (Dialog(tab="Dynamics", group="Valve"));
    parameter Modelica.Blocks.Types.Init initVal=Modelica.Blocks.Types.Init.InitialOutput
      "Type of initialization (no init/steady state/initial state/initial output)"
      annotation (Dialog(tab="Dynamics", group="Valve"));
    parameter Real yVal_start=1 "Initial position of actuator"
      annotation (Dialog(tab="Dynamics", group="Valve"));
  
    // Pump
    parameter Modelica.Fluid.Types.Dynamics energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial
      "Type of energy balance: dynamic (3 initialization options) or steady state"
      annotation (Dialog(tab="Dynamics", group="Pump"));
    parameter Modelica.Units.SI.Time tau=1
      "Time constant of fluid volume for nominal flow, used if energy or mass balance is dynamic"
      annotation (Dialog(tab="Dynamics", group="Pump"));
    parameter Boolean use_riseTime=true
      "Set to true to continuously change motor speed using risetime from instance dat"
      annotation (Dialog(tab="Dynamics", group="Pump"));
    parameter Real yPum_start=0 "Initial value of speed"
      annotation (Dialog(tab="Dynamics", group="Pump"));
    parameter Boolean addPowerToMedium=true
      "Set to false to avoid any power from the pump (=heat and flow work) being added to medium (may give simpler equations)";
  
    // Valve controller parameters
    parameter Buildings.Controls.OBC.CDL.Types.SimpleController controllerTypeVal=Buildings.Controls.OBC.CDL.Types.SimpleController.PI
      "Type of controller for valve"
      annotation(Dialog(group="Valve controller"));
    parameter Real kVal=1 "Gain of controller for valve"
      annotation(Dialog(group="Valve controller"));
    parameter Real TiVal=120
      "Time constant of integrator block of valve controller"
      annotation(Dialog(group="Valve controller",
        enable=controllerTypeVal<>Buildings.Controls.OBC.CDL.Types.SimpleController.P));
    parameter Real TdVal=0.1
      "Time constant of derivative block for valve controller"
      annotation(Dialog(group="Valve controller",
        enable=controllerTypeVal==Buildings.Controls.OBC.CDL.Types.SimpleController.PID));
  
    // Pump controller parameters
    parameter Buildings.Controls.OBC.CDL.Types.SimpleController controllerTypePum=Buildings.Controls.OBC.CDL.Types.SimpleController.PI
      "Type of controller for pump"
      annotation(Dialog(group="Pump controller"));
    parameter Real kPum=1 "Gain of controller for pump"
      annotation(Dialog(group="Pump controller"));
    parameter Real TiPum=120
      "Time constant of integrator block of pump controller"
      annotation(Dialog(group="Pump controller",
        enable=controllerTypePum<>Buildings.Controls.OBC.CDL.Types.SimpleController.P));
    parameter Real TdPum=0.1
      "Time constant of derivative block for pump controller"
      annotation(Dialog(group="Pump controller",
        enable=controllerTypePum==Buildings.Controls.OBC.CDL.Types.SimpleController.PID));
  
    // Connectors
    Buildings.Controls.OBC.CDL.Interfaces.RealInput TSet(
      final unit="K",
      displayUnit="degC")
      "Set point temperature for water leaving to the IT rack"
     annotation (Placement(transformation(
        extent={{-140,80},{-100,120}}),
       iconTransformation(extent={{-140,0},{-100,40}})));
    Buildings.Controls.OBC.CDL.Interfaces.RealInput dpSet(min=0, final unit="Pa")
      "Set point for static pressure provided by CDU" annotation (Placement(
          transformation(extent={{-140,-120},{-100,-80}}), iconTransformation(
            extent={{-140,-40},{-100,0}})));
    Modelica.Blocks.Interfaces.RealOutput P(
      final unit="W")
      "Electrical power consumed by pump"
      annotation (Placement(transformation(extent={{100,80},{120,100}}),
          iconTransformation(extent={{100,80},{120,100}})));
  
    // Components
    Buildings.Controls.OBC.CDL.Reals.PID conVal(
      u_s(final unit="K", displayUnit="degC"),
      u_m(final unit="K", displayUnit="degC"),
      final controllerType=controllerTypeVal,
      final k=kVal,
      final Ti=TiVal,
      final Td=TdVal,
      final reverseActing=false,
      r=10,
      xi_start=1)
      "Controller for valve"
      annotation (Placement(transformation(extent={{-80,90},{-60,110}})));
    Buildings.Controls.OBC.CDL.Reals.PID conPum(
      u_s(final unit="Pa"),
      u_m(final unit="Pa"),
      final controllerType=controllerTypePum,
      final k=kPum,
      final Ti=TiPum,
      final Td=TdPum,
      final reverseActing=true,
      r=dat.dpPumpExt_nominal,
      xi_start=1)
      "Controller for pump"
      annotation (Placement(transformation(extent={{-10,-110},{10,-90}})));
    replaceable Buildings.Fluid.Interfaces.PartialFourPortInterface hex
      constrainedby Buildings.Fluid.Interfaces.PartialFourPortInterface(
        redeclare final package Medium1 = MediumPla,
        redeclare final package Medium2 = MediumRac,
        final allowFlowReversal1=allowFlowReversalPla,
        final allowFlowReversal2=allowFlowReversalRac,
        final m1_flow_nominal=mPla_flow_nominal,
        final m2_flow_nominal=mRac_flow_nominal,
        final show_T=show_T) "Heat exchanger"
      annotation (Placement(transformation(extent={{-10,-10},{10,10}})));
  
    Buildings.Fluid.Actuators.Valves.TwoWayEqualPercentage val(
      redeclare final package Medium = MediumPla,
      final allowFlowReversal=allowFlowReversalPla,
      m_flow_nominal=dat.mPla_flow_nominal,
      final from_dp=from_dpPla,
      final linearized=linearizeFlowResistancePla,
      final CvData=Buildings.Fluid.Types.CvTypes.OpPoint,
      dpValve_nominal=dat.dpValve_nominal,
      final use_strokeTime=use_strokeTime,
      final strokeTime=dat.strokeTime,
      final init=initVal,
      final y_start=yVal_start) "Control valve on chilled water side" annotation
      (Placement(transformation(
          extent={{-10,-10},{10,10}},
          rotation=0,
          origin={-50,60})));
  
    // Use sqrt for efficiency because input is the total efficiency, but this is split up into a
    // motor and a hyraulic efficiency which are then multiplied with each other.
    Buildings.Fluid.Movers.SpeedControlled_y pum(
      redeclare final package Medium = MediumRac,
      energyDynamics=energyDynamics,
      final allowFlowReversal=allowFlowReversalRac,
      addPowerToMedium=addPowerToMedium,
      final tau=tau,
      final use_riseTime=use_riseTime,
      final riseTime=dat.riseTime,
      final y_start=yPum_start,
      per(
        pressure=pumpHeadMonotone,
        powerOrEfficiencyIsHydraulic=true,
        etaHydMet=Buildings.Fluid.Movers.BaseClasses.Types.HydraulicEfficiencyMethod.Efficiency_VolumeFlowRate,
        etaMotMet=Buildings.Fluid.Movers.BaseClasses.Types.MotorEfficiencyMethod.Efficiency_VolumeFlowRate,
        efficiency(
          V_flow=dat.pumpEfficiency.V_flow,
          eta={sqrt(dat.pumpEfficiency.eta[i]) for i in 1:size(dat.pumpEfficiency.eta, 1)}),
        motorEfficiency(
          V_flow=dat.pumpEfficiency.V_flow,
          eta={sqrt(dat.pumpEfficiency.eta[i]) for i in 1:size(dat.pumpEfficiency.eta, 1)})),
      final inputType=Buildings.Fluid.Types.InputType.Continuous,
      final init=Modelica.Blocks.Types.Init.InitialOutput)
      "Pump on IT side" annotation (
        Placement(transformation(
          extent={{10,10},{-10,-10}},
          rotation=90,
          origin={-20,-40})));
  
    Buildings.Fluid.FixedResistances.PressureDrop fil(
      redeclare final package Medium = MediumRac,
      final allowFlowReversal=allowFlowReversalRac,
      final m_flow_nominal=mRac_flow_nominal,
      final dp_nominal=dat.dpFilRac_nominal,
      final n=dat.nFilRac)
      "Filter"
      annotation (Placement(transformation(
          extent={{-10,-10},{10,10}},
          rotation=180,
        origin={-40,-60})));
  
    Buildings.Fluid.Storage.ExpansionVessel exp(
      redeclare package Medium = MediumRac,
      final V_start=dat.VExp) "Expansion vessel"
      annotation (Placement(transformation(extent={{-60,-8},{-40,12}})));
  
    Buildings.Fluid.Sensors.RelativePressure senRelPre(
      redeclare package Medium = MediumRac)
      "Differential pressure sensor"
      annotation (Placement(transformation(extent={{-10,-130},{10,-150}})));
    FixedStructureTemperatureTwoPort senTemRacSup(
      redeclare final package Medium = MediumRac,
      final allowFlowReversal=allowFlowReversalRac,
      final m_flow_nominal=mRac_flow_nominal)
      "Temperature sensor for medium leaving towards IT racks"
      annotation (Placement(transformation(extent={{-60,-70},{-80,-50}})));
  
    parameter Buildings.Fluid.Movers.BaseClasses.Characteristics.flowParameters pumpHeadMonotone(
      V_flow=dat.pumpHead.V_flow,
      dp=if pumpDP_isMonotonicDecreasing then dat.pumpHead.dp
         else
          cat(1,
            {max(dat.pumpHead.dp[i], (1 + (nPumpDat-i)/nPumpDat/100) * max(dat.pumpHead.dp[i+1:nPumpDat])) for i in 1:nPumpDat-1},
             {dat.pumpHead.dp[nPumpDat]}))
      "Actual head of the pump, corrected to impose a minimum descent of the pump curve";
  
  protected
    final parameter Integer nPumpDat = size(dat.pumpHead.dp, 1)
      "Number of support point for pump data";
  
    final parameter Boolean pumpDP_isMonotonicDecreasing = (dat.pumpHead.dp[1] > dat.pumpHead.dp[end]) and
      Buildings.Utilities.Math.Functions.isMonotonic(
        x=dat.pumpHead.dp,
        strict=false)
      "Flag, true if the pump pressure drop is monotonic";
  initial equation
    if checkMedia then
      // Assert that the media are consistent with the medium types declared in the parameter record
      assert(
        (dat.medPla == Buildings.Fluid.DataCenters.CDUs.Types.Media.Water and
          Modelica.Utilities.Strings.find(MediumPla.mediumName, "Water") > 0) or
        (dat.medPla == Buildings.Fluid.DataCenters.CDUs.Types.Media.EthyleneGlycol and
          Modelica.Utilities.Strings.find(MediumPla.mediumName, "EthyleneGlycol") > 0) or
        (dat.medPla == Buildings.Fluid.DataCenters.CDUs.Types.Media.PropyleneGlycol and
          Modelica.Utilities.Strings.find(MediumPla.mediumName, "PropyleneGlycol") > 0),
        "In " + getInstanceName() + ": The plant-side medium '" + MediumPla.mediumName
        + "' does not match the medium type dat.medPla = "
        + String(dat.medPla) + " declared in the parameter record."
        + "\nSet the parameter checkMedia=false to avoid this check.");
      assert(
        (dat.medRac == Buildings.Fluid.DataCenters.CDUs.Types.Media.Water and
          Modelica.Utilities.Strings.find(MediumRac.mediumName, "Water") > 0) or
        (dat.medRac == Buildings.Fluid.DataCenters.CDUs.Types.Media.EthyleneGlycol and
          Modelica.Utilities.Strings.find(MediumRac.mediumName, "EthyleneGlycol") > 0) or
        (dat.medRac == Buildings.Fluid.DataCenters.CDUs.Types.Media.PropyleneGlycol and
          Modelica.Utilities.Strings.find(MediumRac.mediumName, "PropyleneGlycol") > 0),
        "In " + getInstanceName() + ": The rack-side medium '" + MediumRac.mediumName
        + "' does not match the medium type dat.medRac = "
        + String(dat.medRac) + " declared in the parameter record."
        + "\nSet the parameter checkMedia=false to avoid this check.");
    end if;
    assert(pumpDP_isMonotonicDecreasing,
      "In " + getInstanceName() + ": Parameter dat.pumpHead is not monotonic decreasing.
  This is usually if dat.dpHexRac_nominal + dat.dpFilRac_nominal are too large compared to the decrease in dat.pumpExtHead.
  The model will use pumpHeadMonotone instead of dat.pumpHead. Please check your data to avoid this warning.
  Model has the following parameters:
    dat.dpHexRac_nominal + dpFilRac_nominal = " + String(dat.dpHexRac_nominal) + " + " + String(dat.dpFilRac_nominal) + " = " + String(dat.dpHexRac_nominal + dat.dpFilRac_nominal) + " Pa
    dat.pumpExtHead.dp[1] - dat.pumpExtHead.dp[end] =          " + String(dat.pumpExtHead.dp[1] - dat.pumpExtHead.dp[end]) + " Pa.",
      level=AssertionLevel.warning);
  equation
    connect(port_aPla, val.port_a)
      annotation (Line(points={{-100,60},{-60,60}},          color={0,127,255}));
    connect(val.port_b, hex.port_a1)
      annotation (Line(points={{-40,60},{-20,60},{-20,6},{-10,6}},
                                                          color={0,127,255}));
    connect(hex.port_b1, port_bPla) annotation (Line(points={{10,6},{40,6},{40,60},{
            100,60}}, color={0,127,255}));
    connect(pum.port_a, hex.port_b2)
      annotation (Line(points={{-20,-30},{-20,-6},{-10,-6}}, color={0,127,255}));
    connect(pum.P, P) annotation (Line(points={{-11,-51},{-11,-80},{68,-80},{68,90},
            {110,90}}, color={0,0,127}));
    connect(pum.port_a, exp.port_a)
      annotation (Line(points={{-20,-30},{-20,-20},{-50,-20},{-50,-8}},
                                                           color={0,127,255}));
    connect(senRelPre.port_b, port_aRac) annotation (Line(points={{10,-140},{40,-140},
            {40,-60},{100,-60}}, color={0,127,255}));
    connect(senRelPre.port_a, port_bRac) annotation (Line(points={{-10,-140},{-88,
            -140},{-88,-60},{-100,-60}}, color={0,127,255}));
    connect(dpSet, conPum.u_s)
      annotation (Line(points={{-120,-100},{-12,-100}}, color={0,0,127}));
    connect(senRelPre.p_rel, conPum.u_m) annotation (Line(points={{0,-131},{0,-112}},
                                    color={0,0,127}));
    connect(TSet, conVal.u_s)
      annotation (Line(points={{-120,100},{-82,100}}, color={0,0,127}));
    connect(senTemRacSup.T, conVal.u_m)
      annotation (Line(points={{-70,-49},{-70,88}}, color={0,0,127}));
    connect(conVal.y, val.y)
      annotation (Line(points={{-58,100},{-50,100},{-50,72}}, color={0,0,127}));
    connect(conPum.y, pum.y) annotation (Line(points={{12,-100},{20,-100},{20,-40},
            {-8,-40}}, color={0,0,127}));
    connect(senTemRacSup.port_b, port_bRac)
      annotation (Line(points={{-80,-60},{-100,-60}}, color={0,127,255}));
    connect(senTemRacSup.port_a, fil.port_b)
      annotation (Line(points={{-60,-60},{-50,-60}}, color={0,127,255}));
    connect(fil.port_a, pum.port_b) annotation (Line(points={{-30,-60},{-20,-60},
            {-20,-50}}, color={0,127,255}));
    connect(hex.port_a2, port_aRac) annotation (Line(points={{10,-6},{40,-6},{40,
            -60},{100,-60}}, color={0,127,255}));
  end OperationalCDUBase;

  model OperationalCDU_epsNTU "Unchanged Buildings14 epsilon-NTU CDU with fixed sensor structure"
    extends
      OperationalCDUBase(
        redeclare Buildings.Fluid.HeatExchangers.PlateHeatExchangerEffectivenessNTU hex(
        final from_dp1=from_dpPla,
        final dp1_nominal=dat.dpHexPla_nominal,
        final linearizeFlowResistance1=linearizeFlowResistancePla,
        final n1=dat.nPla,
        final deltaM1=dat.deltaMPla,
        final from_dp2=from_dpRac,
        final dp2_nominal=dat.dpHexRac_nominal,
        final linearizeFlowResistance2=linearizeFlowResistanceRac,
        final n2=dat.nRac,
        final deltaM2=dat.deltaMRac,
        configuration=Buildings.Fluid.Types.HeatExchangerConfiguration.CounterFlow,
        final use_Q_flow_nominal=true,
        final Q_flow_nominal=dat.Q_flow_nominal,
        final T_a1_nominal=dat.TPlaIn_nominal,
        final T_a2_nominal=dat.TRacIn_nominal,
        final r_nominal=dat.r_nominal,
        final nCon1=dat.nConPla,
        final nCon2=dat.nConRac));
  
  end OperationalCDU_epsNTU;

  model AirRack "Closed air loop with native server rack and sensible CRAH coil"
    parameter Real designPower(unit="W")=20000;
    parameter Real mWater(unit="kg/s")=designPower/(Water.cp_const*8);
    parameter Buildings.Fluid.DataCenters.Racks.Air.Data.Generic dat(PIT_nominal=designPower,PFan_nominal=.02*designPower,TIn_nominal=298.15,TOut_nominal=313.15);
    Modelica.Fluid.Interfaces.FluidPort_a waterIn(redeclare package Medium=Water) annotation(Placement(transformation(extent={{-110,-70},{-90,-50}})));
    Modelica.Fluid.Interfaces.FluidPort_b waterOut(redeclare package Medium=Water) annotation(Placement(transformation(extent={{90,-70},{110,-50}})));
    Modelica.Blocks.Interfaces.RealInput P(unit="W") annotation(Placement(transformation(extent={{-120,50},{-100,70}})));
    Buildings.Fluid.DataCenters.Racks.Air.Rack_P rack(redeclare package Medium=Air,dat=dat,fanSpeed=[0,.3;1,1],energyDynamics=Modelica.Fluid.Types.Dynamics.DynamicFreeInitial,T_start=303.15) annotation(Placement(transformation(extent={{-60,15},{-30,45}})));
    Buildings.Fluid.HeatExchangers.DryCoilEffectivenessNTU coil(redeclare package Medium1=Water,redeclare package Medium2=Air,m1_flow_nominal=mWater,m2_flow_nominal=dat.m_flow_nominal,dp1_nominal=10000,dp2_nominal=300,Q_flow_nominal=-designPower,T_a1_nominal=291.15,T_a2_nominal=313.15,use_Q_flow_nominal=true,configuration=Buildings.Fluid.Types.HeatExchangerConfiguration.CounterFlow,allowFlowReversal1=false,allowFlowReversal2=false) annotation(Placement(transformation(extent={{30,15},{60,45}})));
    Buildings.Fluid.Movers.FlowControlled_m_flow crahFan(redeclare package Medium=Air,m_flow_nominal=dat.m_flow_nominal,dp_nominal=800,inputType=Buildings.Fluid.Types.InputType.Constant,use_riseTime=false,energyDynamics=Modelica.Fluid.Types.Dynamics.SteadyState) annotation(Placement(transformation(extent={{30,-35},{0,-5}})));
    Buildings.Fluid.MixingVolumes.MixingVolume airVolume(redeclare package Medium=Air,V=15,nPorts=2,m_flow_nominal=dat.m_flow_nominal,massDynamics=Modelica.Fluid.Types.Dynamics.SteadyState,energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,T_start=298.15) annotation(Placement(transformation(extent={{-45,-35},{-75,-5}})));
    Buildings.Fluid.Sources.Boundary_pT airPressure(redeclare package Medium=Air,nPorts=1,p=101325,T=298.15) annotation(Placement(transformation(extent={{-85,-15},{-65,5}})));
    Buildings.Fluid.Sensors.TemperatureTwoPort inlet(redeclare package Medium=Air,m_flow_nominal=dat.m_flow_nominal,tau=0) annotation(Placement(transformation(extent={{-90,15},{-70,35}})));
    output Real PServerFan(unit="W");output Real PCoolingFan(unit="W");output Real PFans(unit="W");output Real TInlet(unit="K");output Real storedEnergy(unit="J");
  equation
    connect(P,rack.P) annotation(Line(points={{-110,60},{-75,60},{-75,37.5},{-63,37.5}},color={0,0,127}));
    connect(inlet.port_b,rack.port_a) annotation(Line(points={{-70,25},{-65,25},{-65,30},{-60,30}},color={0,127,255}));
    connect(rack.port_b,coil.port_a2) annotation(Line(points={{-30,30},{-15,30},{-15,10},{75,10},{75,21},{60,21}},color={0,127,255}));
    connect(coil.port_b2,crahFan.port_a) annotation(Line(points={{30,21},{15,21},{15,0},{45,0},{45,-20},{30,-20}},color={0,127,255}));
    connect(crahFan.port_b,airVolume.ports[1]) annotation(Line(points={{0,-20},{-45,-20},{-45,-35},{-60,-35}},color={0,127,255}));
    connect(airVolume.ports[2],inlet.port_a) annotation(Line(points={{-60,-35},{-100,-35},{-100,25},{-90,25}},color={0,127,255}));
    connect(airPressure.ports[1],inlet.port_a) annotation(Line(points={{-65,-5},{-100,-5},{-100,25},{-90,25}},color={0,127,255}));
    connect(waterIn,coil.port_a1) annotation(Line(points={{-100,-60},{15,-60},{15,39},{30,39}},color={0,127,255}));
    connect(coil.port_b1,waterOut) annotation(Line(points={{60,39},{80,39},{80,-60},{100,-60}},color={0,127,255}));
    PServerFan=rack.PFan;PCoolingFan=crahFan.P;PFans=PServerFan+PCoolingFan;TInlet=inlet.T;storedEnergy=rack.vol.U+airVolume.U;
    annotation(Icon(graphics={Rectangle(extent={{-100,-85},{100,85}},lineColor={32,127,136},fillColor={225,242,243},fillPattern=FillPattern.Solid),Text(extent={{-90,50},{90,-10}},textString="Air rack + CRAH"),Text(extent={{-90,-12},{90,-45}},textString="%designPower W")}));
  end AirRack;

  model RearDoorRack "Native air rack with active rear-door heat exchanger"
    parameter Real designPower(unit="W")=40000;
    parameter Real mWater(unit="kg/s")=designPower/(Water.cp_const*8);
    parameter Buildings.Fluid.DataCenters.Racks.Air.Data.Generic dat(PIT_nominal=designPower,PFan_nominal=.02*designPower,TIn_nominal=298.15,TOut_nominal=313.15);
    parameter Buildings.Fluid.DataCenters.Racks.RearDoorHeatExchangers.Data.Active.Generic hexDat(mAir_flow_nominal=dat.m_flow_nominal,mCoo_flow_nominal=mWater,Q_flow_nominal=-designPower,TAirIn_nominal=313.15,TCooIn_nominal=291.15,dpAir_nominal=100,dpCoo_nominal=30000,eta_nominal=.65);
    Modelica.Fluid.Interfaces.FluidPort_a waterIn(redeclare package Medium=Water) annotation(Placement(transformation(extent={{-110,-70},{-90,-50}})));
    Modelica.Fluid.Interfaces.FluidPort_b waterOut(redeclare package Medium=Water) annotation(Placement(transformation(extent={{90,-70},{110,-50}})));
    Modelica.Blocks.Interfaces.RealInput P(unit="W") annotation(Placement(transformation(extent={{-120,50},{-100,70}})));
    Buildings.Fluid.DataCenters.Racks.Air.Rack_P rack(redeclare package Medium=Air,dat=dat,fanSpeed=[0,.3;1,1],energyDynamics=Modelica.Fluid.Types.Dynamics.DynamicFreeInitial,T_start=303.15) annotation(Placement(transformation(extent={{-60,15},{-30,45}})));
    Buildings.Fluid.DataCenters.Racks.RearDoorHeatExchangers.Active door(redeclare package MediumAir=Air,redeclare package MediumCoo=Water,dat=hexDat,energyDynamics=Modelica.Fluid.Types.Dynamics.SteadyState,allowFlowReversalAir=false,allowFlowReversalCoo=false) annotation(Placement(transformation(extent={{30,15},{60,45}})));
    Buildings.Fluid.MixingVolumes.MixingVolume airVolume(redeclare package Medium=Air,V=10,nPorts=2,m_flow_nominal=dat.m_flow_nominal,massDynamics=Modelica.Fluid.Types.Dynamics.SteadyState,energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,T_start=298.15) annotation(Placement(transformation(extent={{-20,-35},{-50,-5}})));
    Buildings.Fluid.Sources.Boundary_pT airPressure(redeclare package Medium=Air,nPorts=1,p=101325,T=298.15) annotation(Placement(transformation(extent={{-80,-25},{-60,-5}})));
    Buildings.Fluid.Sensors.TemperatureTwoPort inlet(redeclare package Medium=Air,m_flow_nominal=dat.m_flow_nominal,tau=0) annotation(Placement(transformation(extent={{-90,15},{-70,35}})));
    output Real PServerFan(unit="W");output Real PCoolingFan(unit="W");output Real PFans(unit="W");output Real TInlet(unit="K");output Real storedEnergy(unit="J");
  equation
    connect(P,rack.P) annotation(Line(points={{-110,60},{-75,60},{-75,37.5},{-63,37.5}},color={0,0,127}));
    connect(inlet.port_b,rack.port_a) annotation(Line(points={{-70,25},{-65,25},{-65,30},{-60,30}},color={0,127,255}));
    connect(rack.port_b,door.portAir_a) annotation(Line(points={{-30,30},{0,30},{0,21},{30,21}},color={0,127,255}));
    connect(door.portAir_b,airVolume.ports[1]) annotation(Line(points={{60,21},{80,21},{80,-45},{-35,-45},{-35,-35}},color={0,127,255}));
    connect(airVolume.ports[2],inlet.port_a) annotation(Line(points={{-35,-35},{-100,-35},{-100,25},{-90,25}},color={0,127,255}));
    connect(airPressure.ports[1],inlet.port_a) annotation(Line(points={{-60,-15},{-100,-15},{-100,25},{-90,25}},color={0,127,255}));
    connect(waterIn,door.portCoo_a) annotation(Line(points={{-100,-60},{15,-60},{15,39},{30,39}},color={0,127,255}));
    connect(door.portCoo_b,waterOut) annotation(Line(points={{60,39},{80,39},{80,-60},{100,-60}},color={0,127,255}));
    PServerFan=rack.PFan;PCoolingFan=door.PFan;PFans=PServerFan+PCoolingFan;TInlet=inlet.T;storedEnergy=rack.vol.U+airVolume.U;
    annotation(Icon(graphics={Rectangle(extent={{-100,-85},{100,85}},lineColor={117,0,20},fillColor={249,231,234},fillPattern=FillPattern.Solid),Text(extent={{-90,50},{90,-10}},textString="Rack + active RDHx"),Text(extent={{-90,-12},{90,-45}},textString="%designPower W")}));
  end RearDoorRack;


  model CDULoop "Native CDU with isolated rack-water loop and internal speed-controlled pump"
    parameter Real QNom(unit="W")=20e6;
    parameter Real rackSet(unit="K")=293.15 "Actual leaving-rack-water control target" annotation(Evaluate=false);
    parameter Real rackDesignSet(unit="K")=293.15 "Fixed nominal leaving-rack-water design condition";
    parameter Real designChwSet(unit="K")=291.15 "Fixed nominal plant-side design temperature";
    parameter Real valveGain=.25 annotation(Evaluate=false);
    parameter Real valveTi(unit="s")=120 annotation(Evaluate=false);
    parameter Real pumpGain=.5 annotation(Evaluate=false);
    parameter Real pumpTi(unit="s")=60 annotation(Evaluate=false);
    parameter Real rackPressureSet(unit="Pa")=60000 annotation(Evaluate=false);
    parameter Boolean enableActuatorDynamics=true annotation(Evaluate=true);
    parameter Real valveStrokeTime(unit="s",min=1e-3)=120 annotation(Evaluate=false);
    parameter Real pumpRiseTime(unit="s",min=1e-3)=30 annotation(Evaluate=false);
    parameter Real sensorTau(unit="s",min=1e-3)=1 "Existing nominal-flow sensor lag; strictly positive fixed structural branch" annotation(Evaluate=false);
    input Real rackControlSet(unit="K")=rackSet "Actual target input, independent of fixed nominal design";
    input Real rackPressureControlSet(unit="Pa")=rackPressureSet;
    parameter Real mNom(unit="kg/s")=QNom/(Water.cp_const*8);
    parameter Buildings.Fluid.DataCenters.CDUs.LiquidToLiquid.Data.Generic_epsNTU dat(
      Q_flow_nominal=-QNom,TRacOut_nominal=rackDesignSet,TApp_nominal=rackDesignSet-designChwSet,
      strokeTime=valveStrokeTime,riseTime=pumpRiseTime,
      mPla_flow_nominal=mNom,mRac_flow_nominal=mNom,dpHexPla_nominal=40000,dpHexRac_nominal=25000,
      dpValve_nominal=40000,dpFilRac_nominal=15000,dpPumpExt_nominal=60000,
      medPla=Buildings.Fluid.DataCenters.CDUs.Types.Media.Water,phiGlyPla=0,
      medRac=Buildings.Fluid.DataCenters.CDUs.Types.Media.Water,phiGlyRac=0,
      pumpExtHead(V_flow=mNom/Water.d_const*{0,.25,.5,.75,1,1.25},dp=60000*{2,1.95,1.8,1.5,1,.2}));
    OperationalCDU_epsNTU cdu(
      redeclare package MediumPla=Water,redeclare package MediumRac=Water,
      dat=dat,allowFlowReversalPla=false,allowFlowReversalRac=false,
      use_riseTime=enableActuatorDynamics,use_strokeTime=enableActuatorDynamics,yPum_start=1,yVal_start=.7,
      senTemRacSup(tau=sensorTau),
      energyDynamics=Modelica.Fluid.Types.Dynamics.SteadyState,kVal=valveGain,TiVal=valveTi,kPum=pumpGain,TiPum=pumpTi)
      annotation(Placement(transformation(extent={{-25,-25},{25,25}})));
    Modelica.Fluid.Interfaces.FluidPort_a facilityIn(redeclare package Medium=Water) annotation(Placement(transformation(extent={{-110,50},{-90,70}})));
    Modelica.Fluid.Interfaces.FluidPort_b facilityOut(redeclare package Medium=Water) annotation(Placement(transformation(extent={{90,50},{110,70}})));
    Modelica.Fluid.Interfaces.FluidPort_b rackSupply(redeclare package Medium=Water) annotation(Placement(transformation(extent={{-110,-70},{-90,-50}})));
    Modelica.Fluid.Interfaces.FluidPort_a rackReturn(redeclare package Medium=Water) annotation(Placement(transformation(extent={{90,-70},{110,-50}})));
  equation
    cdu.TSet=rackControlSet;cdu.dpSet=rackPressureControlSet;
    connect(facilityIn,cdu.port_aPla) annotation(Line(points={{-100,60},{-50,60},{-50,15},{-25,15}},color={0,127,255}));
    connect(cdu.port_bPla,facilityOut) annotation(Line(points={{25,15},{50,15},{50,60},{100,60}},color={255,80,40}));
    connect(cdu.port_bRac,rackSupply) annotation(Line(points={{-25,-15},{-50,-15},{-50,-60},{-100,-60}},color={0,127,255}));
    connect(rackReturn,cdu.port_aRac) annotation(Line(points={{100,-60},{50,-60},{50,-15},{25,-15}},color={255,80,40}));
    annotation(Icon(graphics={Rectangle(extent={{-100,-90},{100,90}},lineColor={117,0,20},fillColor={250,239,242},fillPattern=FillPattern.Solid),Text(extent={{-95,55},{95,0}},textString="Native CDU"),Text(extent={{-95,0},{95,-45}},textString="HX + valve + pump + PI")}),Diagram(coordinateSystem(extent={{-120,-100},{120,100}})));
  end CDULoop;

  model Plant "Three parallel24MW native chillers, actual pumps and shared moist-air heat rejection with a physical basin"
    parameter Real capacity(unit="W")=72e6;
    parameter Real chwSet(unit="K")=291.15 "Actual chilled-water control target, independent of chiller nominal data" annotation(Evaluate=false);
    input Real chwControlSet(unit="K")=chwSet;
    parameter Real mPrimary(unit="kg/s")=60e6/(Water.cp_const*8);
    parameter Real mCondenser(unit="kg/s")=96e6/(Water.cp_const*6);
    Modelica.Blocks.Interfaces.RealInput dryBulb(unit="K") annotation(Placement(transformation(extent={{-140,90},{-100,130}})));
    Modelica.Blocks.Interfaces.RealInput humidity annotation(Placement(transformation(extent={{-140,65},{-100,105}})));
    Modelica.Blocks.Interfaces.RealInput pressure(unit="Pa") annotation(Placement(transformation(extent={{-140,40},{-100,80}})));
    Modelica.Fluid.Interfaces.FluidPort_b supply(redeclare package Medium=Water) annotation(Placement(transformation(extent={{-110,10},{-90,30}})));
    Modelica.Fluid.Interfaces.FluidPort_a returnWater(redeclare package Medium=Water) annotation(Placement(transformation(extent={{-110,-70},{-90,-50}})));
    Buildings.Fluid.Chillers.Carnot_TEva chiller[3](redeclare each package Medium1=Water,redeclare each package Medium2=Water,
      each QEva_flow_nominal=-capacity/3,each QEva_flow_min=-capacity/3,
      each dTEva_nominal=-capacity/(Water.cp_const*mPrimary),each dTCon_nominal=capacity*(1+1/6)/(Water.cp_const*mCondenser),
      each etaCarnot_nominal=.35,each TEva_nominal=291.15,each TCon_nominal=308.15,
      each dp1_nominal=30000,each dp2_nominal=30000,each energyDynamics=Modelica.Fluid.Types.Dynamics.SteadyState,
      each allowFlowReversal1=false,each allowFlowReversal2=false) annotation(Placement(transformation(extent={{-15,-15},{15,15}})));
    Buildings.Fluid.Movers.FlowControlled_dp primaryPump(redeclare package Medium=Water,
      m_flow_nominal=mPrimary,dp_nominal=150000,inputType=Buildings.Fluid.Types.InputType.Constant,
      use_riseTime=false,energyDynamics=Modelica.Fluid.Types.Dynamics.SteadyState)
      annotation(Placement(transformation(extent={{-15,30},{-45,60}})));
    Buildings.Fluid.MixingVolumes.MixingVolume supplyTank(redeclare package Medium=Water,V=100,nPorts=2,m_flow_nominal=mPrimary,
      energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,T_start=291.15) annotation(Placement(transformation(extent={{-80,20},{-60,40}})));
    Buildings.Fluid.MixingVolumes.MixingVolume returnTank(redeclare package Medium=Water,V=100,nPorts=2,m_flow_nominal=mPrimary,
      energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,T_start=299.15) annotation(Placement(transformation(extent={{-80,-65},{-60,-45}})));
    Buildings.Fluid.Sources.Boundary_pT expansion(redeclare package Medium=Water,nPorts=1,p=300000,T=299.15) annotation(Placement(transformation(extent={{-100,-95},{-80,-75}})));
    parameter Real basinInitial(unit="m3")=75 annotation(Evaluate=false);
    parameter Real basinTarget(unit="m3")=75 annotation(Evaluate=false);
    parameter Real basinTrip(unit="m3")=15 annotation(Evaluate=false);
    parameter Real basinRestart(unit="m3")=30 annotation(Evaluate=false);
    parameter Real makeupNormal(unit="kg/s")=100 annotation(Evaluate=false);
    parameter Real makeupRestricted(unit="kg/s")=0 annotation(Evaluate=false);
    parameter Real restrictionStart(unit="s")=14400 annotation(Evaluate=false);
    parameter Real restrictionEnd(unit="s")=21600 annotation(Evaluate=false);
    EvaporativeTower tower(m_flow_nominal=mCondenser,VInitial=basinInitial,VTarget=basinTarget,VTrip=basinTrip,VRestart=basinRestart)
      annotation(Placement(transformation(extent={{50,50},{80,80}})));
    Buildings.Fluid.Movers.FlowControlled_m_flow condenserPump(redeclare package Medium=Water,
      m_flow_nominal=mCondenser,dp_nominal=100000,inputType=Buildings.Fluid.Types.InputType.Continuous,use_riseTime=false,
      energyDynamics=Modelica.Fluid.Types.Dynamics.SteadyState) annotation(Placement(transformation(extent={{80,-30},{50,0}})));
    Buildings.Fluid.MixingVolumes.MixingVolume condenserTank(redeclare package Medium=Water,V=100,nPorts=2,m_flow_nominal=mCondenser,
      energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,T_start=302.15) annotation(Placement(transformation(extent={{25,-60},{45,-40}})));
    Buildings.Fluid.Sources.Boundary_pT condenserExpansion(redeclare package Medium=Water,nPorts=1,p=300000,T=302.15) annotation(Placement(transformation(extent={{80,-85},{60,-65}})));
    Buildings.Utilities.Psychrometrics.TWetBul_TDryBulPhi wetBulb(redeclare package Medium=Air) annotation(Placement(transformation(extent={{10,90},{30,110}})));
    Buildings.Controls.Continuous.LimPID towerControl(k=.15,Ti=180,yMin=0,yMax=1,reverseActing=false,
      initType=Modelica.Blocks.Types.Init.InitialOutput,y_start=.6) annotation(Placement(transformation(extent={{55,90},{75,110}})));
    output Real PCompressor=sum(chiller.P);output Real PPumps=primaryPump.P+condenserPump.P;
    output Real PFan=tower.PFan;output Real QRejected=-tower.Q_flow;
    output Real storedEnergy=supplyTank.U+returnTank.U+condenserTank.U+tower.core.U;
  equation
    for i in 1:3 loop
      chiller[i].TSet=if tower.wetEnabled then chwControlSet else returnTank.heatPort.T+1;
      connect(returnTank.ports[2],chiller[i].port_a2) annotation(Line(points={{-70,-65},{30,-65},{30,-9},{15,-9}},color={255,80,40}));
      connect(chiller[i].port_b2,primaryPump.port_a) annotation(Line(points={{-15,-9},{-30,-9},{-30,20},{10,20},{10,45},{-15,45}},color={0,127,255}));
      connect(condenserTank.ports[2],chiller[i].port_a1) annotation(Line(points={{35,-60},{-30,-60},{-30,9},{-15,9}},color={0,127,255}));
      connect(chiller[i].port_b1,tower.port_a) annotation(Line(points={{15,9},{30,9},{30,65},{50,65}},color={255,80,40}));
    end for;
    connect(primaryPump.port_b,supplyTank.ports[1]) annotation(Line(points={{-45,45},{-70,45},{-70,20}},color={0,127,255}));
    connect(supplyTank.ports[2],supply) annotation(Line(points={{-70,20},{-100,20}},color={0,127,255}));
    connect(returnWater,returnTank.ports[1]) annotation(Line(points={{-100,-60},{-70,-60},{-70,-65}},color={255,80,40}));
    connect(expansion.ports[1],returnWater) annotation(Line(points={{-80,-85},{-100,-85},{-100,-60}},color={0,127,255}));
    connect(tower.port_b,condenserPump.port_a) annotation(Line(points={{80,65},{100,65},{100,-15},{80,-15}},color={0,127,255}));
    connect(condenserPump.port_b,condenserTank.ports[1]) annotation(Line(points={{50,-15},{35,-15},{35,-60}},color={0,127,255}));
    connect(condenserExpansion.ports[1],condenserTank.ports[1]) annotation(Line(points={{60,-75},{35,-75},{35,-60}},color={0,127,255}));
    wetBulb.TDryBul=dryBulb;wetBulb.phi=humidity;wetBulb.p=pressure;
    tower.dryBulb=dryBulb;tower.humidity=humidity;tower.pressure=pressure;
    tower.makeupCap=if time>=restrictionStart and time<restrictionEnd then makeupRestricted else makeupNormal;
    condenserPump.m_flow_in=if tower.wetEnabled then mCondenser else 1e-4*mCondenser;
    towerControl.u_s=max(298.15,wetBulb.TWetBul+5);towerControl.u_m=tower.TLvg;tower.y=towerControl.y;
    annotation(Icon(graphics={Rectangle(extent={{-100,-90},{100,90}},lineColor={32,127,136},fillColor={225,242,243},fillPattern=FillPattern.Solid),Text(extent={{-95,60},{95,15}},textString="3 x24MW chillers"),Text(extent={{-95,10},{95,-25}},textString="FWS + condenser pumps"),Text(extent={{-95,-25},{95,-65}},textString="Moist-air tower + physical basin")}),Diagram(coordinateSystem(extent={{-140,-110},{120,140}}),graphics={Text(extent={{-100,138},{120,118}},textString="Native connected plant: array icon represents3 parallel chillers")}));
  end Plant;

  model Campus "Three halls physically connected to shared native cooling plant"
    parameter String traceFile="";
    parameter String weatherFile="";
    parameter Real coldFraction=.85;
    parameter Boolean enableActuatorDynamics=true "Fixed structural class choice; use IdealCampus for the separate ideal executable" annotation(Evaluate=true);
    parameter Real valveStrokeTimeA(unit="s",min=1e-3)=120 annotation(Evaluate=false);
    parameter Real valveStrokeTimeB(unit="s",min=1e-3)=120 annotation(Evaluate=false);
    parameter Real pumpRiseTimeA(unit="s",min=1e-3)=30 annotation(Evaluate=false);
    parameter Real pumpRiseTimeB(unit="s",min=1e-3)=30 annotation(Evaluate=false);
    parameter Real sensorTauA(unit="s",min=1e-3)=1 annotation(Evaluate=false);
    parameter Real sensorTauB(unit="s",min=1e-3)=1 annotation(Evaluate=false);
    parameter Real waterLedgerEnable(min=0,max=1)=0 "0 disables external reserve screening; 1 enables it after waterLedgerStart" annotation(Evaluate=false);
    parameter Real waterLedgerStart(unit="s",min=0)=10800 "Reserve is assumed at initialVolume after common thermal warmup" annotation(Evaluate=false);
    parameter Real initialVolume(unit="m3",min=0)=10 "External makeup reserve; not tower basin water" annotation(Evaluate=false);
    parameter Real mMin(unit="kg",min=0)=1994 "Minimum valid reserve mass (2 m3 at accounting density997)" annotation(Evaluate=false);
    parameter Real mSupplyMax(unit="kg/s",min=0)=14.33686 "External intake cap:14.38 L/s at accounting density997" annotation(Evaluate=false);
    parameter Real mSupplyRestrictedMax(unit="kg/s",min=0)=5.982 "External intake cap during declared restriction:6 L/s" annotation(Evaluate=false);
    parameter Real waterRestrictionStart(unit="s",min=0)=0 "Temporary intake restriction is opt-in; equal start/end disables it" annotation(Evaluate=false);
    parameter Real waterRestrictionEnd(unit="s",min=0)=0 annotation(Evaluate=false);
    parameter Real refillGain(unit="1/s",min=0)=1/300 "Proportional reserve restoration gain, in addition to current loss feedforward" annotation(Evaluate=false);
    parameter Real refillTarget(unit="m3",min=0)=10 "Require matched initial/final reserve in comparisons" annotation(Evaluate=false);
    constant Real waterAccountingDensity(unit="kg/m3")=997;
    Real waterReserveVolume(unit="m3") "Compatibility alias of physical tower basin, not an independent reserve";
    Boolean waterLedgerActive;
    discrete Boolean waterResourceInvalid(start=false,fixed=true);
    discrete Real firstWaterInvalidTime(unit="s",start=-1,fixed=true);
    Real waterSupplyMassRate(unit="kg/s");Real waterLossMassRate(unit="kg/s");Real waterSupplyCap(unit="kg/s");
    parameter Real valveGainB=.25 "Hall B CDU valve-controller gain" annotation(Evaluate=false);
    parameter Real valveTiB(unit="s")=120 "Hall B valve-controller integral time" annotation(Evaluate=false);
    parameter Real pumpGainB=.5 "Hall B CDU pump-controller gain" annotation(Evaluate=false);
    parameter Real pumpTiB(unit="s")=60 "Hall B pump-controller integral time" annotation(Evaluate=false);
    parameter Real rackPressureB(unit="Pa")=60000 "Hall B CDU external-head target" annotation(Evaluate=false);
    parameter Real rackSetB(unit="K")=305.15 "Hall B actual supply-water target" annotation(Evaluate=false);
    parameter Real chwSet(unit="K")=291.15 "Actual common chilled-water target" annotation(Evaluate=false);
    parameter Real controlStart(unit="s")=10800 "Native time when event control targets begin" annotation(Evaluate=false);
    parameter Real controlEnd(unit="s")=18000 "Native time when common baseline targets are restored" annotation(Evaluate=false);
    parameter Real restoreDuration(unit="s",min=0)=0 "Linear restoration duration after controlEnd" annotation(Evaluate=false);
    Real eventControlFraction;
    parameter Real eventRackSetB(unit="K")=305.15 "Hall B target during the declared intervention window" annotation(Evaluate=false);
    parameter Real eventChwSet(unit="K")=291.15 "Plant chilled-water target during the declared intervention window" annotation(Evaluate=false);
    parameter Real eventRackPressureB(unit="Pa")=60000 "Hall B pressure target during the intervention window" annotation(Evaluate=false);
    parameter Real mHall(unit="kg/s")=20e6/(Water.cp_const*8);
    Modelica.Blocks.Sources.CombiTimeTable trace(tableOnFile=true,fileName=traceFile,tableName="IT",columns={2,3,4},smoothness=Modelica.Blocks.Types.Smoothness.ConstantSegments) annotation(Placement(transformation(extent={{-290,95},{-260,125}})));
    Modelica.Blocks.Sources.CombiTimeTable weaT(tableOnFile=true,fileName=weatherFile,tableName="weather",columns={2}) annotation(Placement(transformation(extent={{125,120},{145,140}})));
    Modelica.Blocks.Sources.CombiTimeTable weaRH(tableOnFile=true,fileName=weatherFile,tableName="weather",columns={3}) annotation(Placement(transformation(extent={{155,120},{175,140}})));
    Modelica.Blocks.Sources.CombiTimeTable weaP(tableOnFile=true,fileName=weatherFile,tableName="weather",columns={4}) annotation(Placement(transformation(extent={{185,120},{205,140}})));
    RearDoorRack rearDoor(designPower=20e6,airVolume(V=2500)) annotation(Placement(transformation(extent={{-235,45},{-165,95}})));
    AirRack air(designPower=20e6,airVolume(V=3750)) annotation(Placement(transformation(extent={{-235,-100},{-165,-50}})));
    AirRack residual(designPower=3e6,airVolume(V=562.5)) annotation(Placement(transformation(extent={{-235,-40},{-190,-5}})));
    parameter Buildings.Fluid.DataCenters.Racks.Liquid.Data.Generic coldData(PIT_nominal=17e6,m_flow_nominal=.85*mHall,dp_nominal=60000,
      theRes(V_flow=.85*mHall/Water.d_const*{.5,.75,1,1.25,1.5},R=15/17e6*{1.5,1.16666666666667,1,.9,.83333333333333},n=1));
    Buildings.Fluid.DataCenters.Racks.Liquid.ColdPlateR_P coldPlates(redeclare package Medium=Water,dat=coldData,allowFlowReversal=false,
      energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,T_start=305.15) annotation(Placement(transformation(extent={{-230,0},{-190,30}})));
    Buildings.Fluid.FixedResistances.PressureDrop rackResistance(redeclare package Medium=Water,m_flow_nominal=mHall,dp_nominal=30000,allowFlowReversal=false) annotation(Placement(transformation(extent={{-155,65},{-135,85}})));
    Buildings.Fluid.FixedResistances.PressureDrop airBalance(redeclare package Medium=Water,m_flow_nominal=mHall,dp_nominal=70000,allowFlowReversal=false) annotation(Placement(transformation(extent={{-130,-90},{-110,-70}})));
    Buildings.Fluid.FixedResistances.PressureDrop residualBalance(redeclare package Medium=Water,m_flow_nominal=.15*mHall,dp_nominal=70000,allowFlowReversal=false) annotation(Placement(transformation(extent={{-135,-40},{-115,-20}})));
    CDULoop cduA(QNom=20e6,rackSet=293.15,rackDesignSet=293.15,enableActuatorDynamics=enableActuatorDynamics,
      valveStrokeTime=valveStrokeTimeA,pumpRiseTime=pumpRiseTimeA,sensorTau=sensorTauA) annotation(Placement(transformation(extent={{-90,45},{-30,95}})));
    CDULoop cduB(QNom=17e6,rackSet=rackSetB,rackDesignSet=305.15,enableActuatorDynamics=enableActuatorDynamics,
      valveStrokeTime=valveStrokeTimeB,pumpRiseTime=pumpRiseTimeB,sensorTau=sensorTauB,valveGain=valveGainB,valveTi=valveTiB,pumpGain=pumpGainB,pumpTi=pumpTiB,rackPressureSet=rackPressureB,
      rackControlSet=rackSetB+eventControlFraction*(eventRackSetB-rackSetB),
      rackPressureControlSet=rackPressureB+eventControlFraction*(eventRackPressureB-rackPressureB)) annotation(Placement(transformation(extent={{-90,-15},{-30,35}})));
    parameter Real basinInitial(unit="m3")=75 annotation(Evaluate=false);
    parameter Real basinTarget(unit="m3")=75 annotation(Evaluate=false);
    parameter Real basinTrip(unit="m3")=15 annotation(Evaluate=false);
    parameter Real basinRestart(unit="m3")=30 annotation(Evaluate=false);
    parameter Real makeupNormal(unit="kg/s")=100 annotation(Evaluate=false);
    parameter Real makeupRestricted(unit="kg/s")=0 annotation(Evaluate=false);
    parameter Real restrictionStart(unit="s")=14400 annotation(Evaluate=false);
    parameter Real restrictionEnd(unit="s")=21600 annotation(Evaluate=false);
    Plant plant(chwSet=chwSet,chwControlSet=chwSet+eventControlFraction*(eventChwSet-chwSet),
      basinInitial=basinInitial,basinTarget=basinTarget,basinTrip=basinTrip,basinRestart=basinRestart,
      makeupNormal=makeupNormal,makeupRestricted=makeupRestricted,restrictionStart=restrictionStart,restrictionEnd=restrictionEnd) annotation(Placement(transformation(extent={{70,-50},{210,70}})));
    output Real z_BasinVolume=plant.tower.core.M/plant.tower.core.rhoWater;
    output Real z_BasinTemperature=plant.tower.core.TBasin;
    output Real z_WetEnabled=if plant.tower.wetEnabled then 1 else 0;
    output Real z_PhysicalMakeup=plant.tower.core.mMakeup;
    output Real z_BasinMassResidual=plant.tower.core.massResidual;
    output Real z_BasinEnergyResidual=plant.tower.core.energyResidual;
    output Real z_QAir=plant.tower.core.QAir;
    output Real z_HMakeup=plant.tower.core.HMakeup;
    output Real z_HLiquidLoss=plant.tower.core.HLossLiquid;
    output Real z_PhysicalMakeupCumulative=plant.tower.core.IMakeup;
    output Real z_IT(unit="W");output Real z_Cooling(unit="W");output Real z_Facility(unit="W");output Real z_Compressor(unit="W");output Real z_Pumps(unit="W");output Real z_Fans(unit="W");
    output Real z_PrimaryPump(unit="W");output Real z_CondenserPump(unit="W");output Real z_CDUPumps[2](each unit="W");
    output Real z_HallIT[3](each unit="W");output Real z_HallSupply[3](each unit="K");output Real z_HallReturn[3](each unit="K");output Real z_HallAir[3](each unit="K");
    output Real z_HallWaterFlow[4](each unit="kg/s");output Real z_RackFlow[2](each unit="kg/s");
    output Real z_CDUHeat[2](each unit="W");output Real z_CDUValve[2];output Real z_CDUSpeed[2];
    output Real z_CDUPressureHead[2](each unit="Pa");output Real z_CDUPressureSet[2](each unit="Pa");
    output Real z_CDUSetpoint[2](each unit="K");output Real z_CDUTemperatureError[2](each unit="K");
    output Real z_CDUValveCommand[2];output Real z_CDUPumpCommand[2];output Real z_ChilledSetpoint(unit="K");
    output Real z_RackPressureDropB(unit="Pa");
    output Real z_InterventionActive;output Real z_EventControlFraction;
    output Real z_CDUSensorTemperature[2](each unit="K") "Lagged controller measurements";
    output Real z_CDUPhysicalSupply[2](each unit="K") "Unlagged fluid outlet temperatures for physical limits";
    output Real z_WaterLossRate(unit="l/s") "Uncapped native evaporation+drift+blowdown demand";
    output Real z_WaterSupplyRate(unit="l/s") "Actual external intake, capped only while reserve ledger is active";
    output Real z_WaterSupplyMassRate(unit="kg/s");output Real z_WaterSupplyCap(unit="kg/s");output Real z_WaterSupplyCap_L_s(unit="l/s");
    output Real z_WaterReserveVolume(unit="m3");output Real z_WaterReserveMass(unit="kg");output Real z_WaterReserveDelta(unit="m3");
    output Real z_WaterReserveTarget(unit="m3");output Real z_WaterMinimumVolume(unit="m3");output Real z_WaterInventoryBalance(unit="m3");
    output Real z_WaterLedgerActive;output Real z_WaterResourceValid "Current physical wet-operation permission; low-water protection disables actual chiller extraction";
    output Real z_WaterBelowMinimum;output Real z_FirstWaterInvalidTime(unit="s");
    output Real z_WaterSupplyCumulative(unit="l",start=0,fixed=true);
    output Real z_WaterLedgerSupply(unit="l",start=0,fixed=true);output Real z_WaterLedgerLoss(unit="l",start=0,fixed=true);
    output Real z_WaterInvalidSeconds(unit="s",start=0,fixed=true) "Time with physical low-water protective interlock active";
    output Real z_WaterBelowMinimumSeconds(unit="s",start=0,fixed=true) "Instantaneous below-minimum reserve duration only";
    output Real z_QEva[3](each unit="W");output Real z_QCon[3](each unit="W");output Real z_COP[3];output Real z_ColdPlateCase(unit="K");
    output Real z_Supply(unit="K");output Real z_Return(unit="K");output Real z_CondenserSupply(unit="K");output Real z_QRejected(unit="W");output Real z_Outdoor(unit="K");output Real z_WetBulb(unit="K");output Real z_TowerSpeed;
    output Real z_StoredEnergy(unit="J");output Real z_MassResidual(unit="kg/s");output Real z_CapacityRatio;
    output Real z_EvapRate(unit="l/s");output Real z_DriftRate(unit="l/s");output Real z_BlowRate(unit="l/s");output Real z_WaterRate(unit="l/s");
    output Real z_EIT(unit="J",start=0,fixed=true);output Real z_ECooling(unit="J",start=0,fixed=true);output Real z_EFacility(unit="J",start=0,fixed=true);output Real z_ERejected(unit="J",start=0,fixed=true);output Real z_Water(unit="l",start=0,fixed=true);output Real z_Evap(unit="l",start=0,fixed=true);output Real z_Drift(unit="l",start=0,fixed=true);output Real z_Blow(unit="l",start=0,fixed=true);
  equation
    // Subtract the native server-fan power from each prescribed IT heat input,
    // so CPU/GPU+assumed other-IT trace power is NOT counted a second time.
    rearDoor.P=max(0,trace.y[1]-rearDoor.PServerFan);
    coldPlates.P=coldFraction*trace.y[2];residual.P=max(0,(1-coldFraction)*trace.y[2]-residual.PServerFan);
    air.P=max(0,trace.y[3]-air.PServerFan);
    plant.dryBulb=weaT.y[1];plant.humidity=weaRH.y[1];plant.pressure=weaP.y[1];
    connect(plant.supply,cduA.facilityIn) annotation(Line(points={{70,22},{0,22},{0,85},{-90,85}},color={0,127,255}));
    connect(plant.supply,cduB.facilityIn) annotation(Line(points={{70,22},{0,22},{0,25},{-90,25}},color={0,127,255}));
    connect(plant.supply,airBalance.port_a) annotation(Line(points={{70,22},{0,22},{0,-110},{-145,-110},{-145,-80},{-130,-80}},color={0,127,255}));
    connect(plant.supply,residualBalance.port_a) annotation(Line(points={{70,22},{0,22},{0,-45},{-150,-45},{-150,-30},{-135,-30}},color={0,127,255}));
    connect(airBalance.port_b,air.waterIn) annotation(Line(points={{-110,-80},{-100,-80},{-100,-112},{-250,-112},{-250,-90},{-235,-90}},color={0,127,255}));
    connect(residualBalance.port_b,residual.waterIn) annotation(Line(points={{-115,-30},{-100,-30},{-100,-45},{-245,-45},{-245,-33},{-235,-33}},color={0,127,255}));
    connect(cduA.facilityOut,plant.returnWater) annotation(Line(points={{-30,85},{35,85},{35,-26},{70,-26}},color={255,80,40}));
    connect(cduB.facilityOut,plant.returnWater) annotation(Line(points={{-30,25},{35,25},{35,-26},{70,-26}},color={255,80,40}));
    connect(air.waterOut,plant.returnWater) annotation(Line(points={{-165,-90},{35,-90},{35,-26},{70,-26}},color={255,80,40}));
    connect(residual.waterOut,plant.returnWater) annotation(Line(points={{-190,-33},{35,-33},{35,-26},{70,-26}},color={255,80,40}));
    connect(cduA.rackSupply,rackResistance.port_a) annotation(Line(points={{-90,55},{-130,55},{-130,95},{-165,95},{-165,75},{-155,75}},color={0,127,255}));
    connect(rackResistance.port_b,rearDoor.waterIn) annotation(Line(points={{-135,75},{-120,75},{-120,110},{-250,110},{-250,55},{-235,55}},color={0,127,255}));
    connect(rearDoor.waterOut,cduA.rackReturn) annotation(Line(points={{-165,55},{-30,55}},color={255,80,40}));
    connect(cduB.rackSupply,coldPlates.port_a) annotation(Line(points={{-90,-5},{-170,-5},{-170,35},{-245,35},{-245,15},{-230,15}},color={0,127,255}));
    connect(coldPlates.port_b,cduB.rackReturn) annotation(Line(points={{-190,15},{-160,15},{-160,-5},{-30,-5}},color={255,80,40}));
    z_HallIT={rearDoor.rack.PTot,coldPlates.P+residual.rack.PTot,air.rack.PTot};z_IT=sum(z_HallIT);
    z_Compressor=plant.PCompressor;z_PrimaryPump=plant.primaryPump.P;z_CondenserPump=plant.condenserPump.P;z_CDUPumps={cduA.cdu.P,cduB.cdu.P};
    z_Pumps=plant.PPumps+sum(z_CDUPumps);z_Fans=plant.PFan+rearDoor.PCoolingFan+residual.PCoolingFan+air.PCoolingFan;
    z_Cooling=z_Compressor+z_Pumps+z_Fans;z_Facility=z_IT/.97+z_Cooling;
    z_CDUSensorTemperature={cduA.cdu.senTemRacSup.T,cduB.cdu.senTemRacSup.T};
    z_CDUPhysicalSupply={Water.temperature(Water.setState_phX(cduA.cdu.port_bRac.p,cduA.cdu.port_bRac.h_outflow)),Water.temperature(Water.setState_phX(cduB.cdu.port_bRac.p,cduB.cdu.port_bRac.h_outflow))};
    z_HallSupply={z_CDUPhysicalSupply[1],z_CDUPhysicalSupply[2],plant.supplyTank.T};
    z_HallReturn={Water.temperature(Water.setState_phX(300000,rearDoor.waterOut.h_outflow)),Water.temperature(Water.setState_phX(300000,coldPlates.port_b.h_outflow)),Water.temperature(Water.setState_phX(300000,air.waterOut.h_outflow))};
    z_HallAir={rearDoor.TInlet,residual.TInlet,air.TInlet};z_RackFlow={cduA.cdu.port_bRac.m_flow,cduB.cdu.port_bRac.m_flow};
    z_HallWaterFlow={cduA.facilityIn.m_flow,cduB.facilityIn.m_flow,residual.waterIn.m_flow,air.waterIn.m_flow};
    z_CDUHeat={cduA.cdu.hex.Q1_flow,cduB.cdu.hex.Q1_flow};z_CDUValve={cduA.cdu.val.y_actual,cduB.cdu.val.y_actual};z_CDUSpeed={cduA.cdu.pum.y_actual,cduB.cdu.pum.y_actual};
    z_CDUPressureHead={cduA.cdu.senRelPre.p_rel,cduB.cdu.senRelPre.p_rel};
    z_CDUPressureSet={cduA.rackPressureControlSet,cduB.rackPressureControlSet};z_CDUSetpoint={cduA.rackControlSet,cduB.rackControlSet};
    z_CDUTemperatureError=z_CDUSensorTemperature-z_CDUSetpoint;
    z_CDUValveCommand={cduA.cdu.conVal.y,cduB.cdu.conVal.y};z_CDUPumpCommand={cduA.cdu.conPum.y,cduB.cdu.conPum.y};
    z_ChilledSetpoint=plant.chwControlSet;z_RackPressureDropB=coldPlates.port_a.p-coldPlates.port_b.p;
    eventControlFraction=if time<controlStart then 0 elseif time<controlEnd then 1 elseif restoreDuration>0 and time<controlEnd+restoreDuration then 1-(time-controlEnd)/max(restoreDuration,1e-6) else 0;
    z_EventControlFraction=eventControlFraction;z_InterventionActive=if eventControlFraction>0 then 1 else 0;
    z_QEva=plant.chiller.QEva_flow;z_QCon=plant.chiller.QCon_flow;z_COP=plant.chiller.COP;z_ColdPlateCase=coldPlates.casTem.TCas;
    z_Supply=plant.supplyTank.T;z_Return=plant.returnTank.T;z_CondenserSupply=plant.condenserTank.T;z_QRejected=plant.QRejected;
    z_Outdoor=weaT.y[1];z_WetBulb=plant.wetBulb.TWetBul;z_TowerSpeed=plant.tower.y;
    z_StoredEnergy=plant.storedEnergy+rearDoor.storedEnergy+residual.storedEnergy+air.storedEnergy+coldPlates.vol.U;
    z_MassResidual=plant.supply.m_flow+sum(z_HallWaterFlow);z_CapacityRatio=-sum(z_QEva)/plant.capacity;
    z_EvapRate=plant.tower.core.mEvap*1000/plant.tower.core.rhoWater;
    z_DriftRate=plant.tower.core.mDrift*1000/plant.tower.core.rhoWater;z_BlowRate=plant.tower.core.mBlow*1000/plant.tower.core.rhoWater;z_WaterRate=z_EvapRate+z_DriftRate+z_BlowRate;
    der(z_EIT)=z_IT;der(z_ECooling)=z_Cooling;der(z_EFacility)=z_Facility;der(z_ERejected)=plant.tower.core.QAir+plant.tower.core.HLossLiquid-plant.tower.core.HMakeup+plant.PFan;
    der(z_Water)=z_WaterRate;der(z_Evap)=z_EvapRate;der(z_Drift)=z_DriftRate;der(z_Blow)=z_BlowRate;
    // Compatibility outputs now track the actual mass/enthalpy-coupled basin.
    waterLedgerActive=true;
    waterReserveVolume=plant.tower.core.M/plant.tower.core.rhoWater;
    waterLossMassRate=plant.tower.core.mLoss;
    waterSupplyCap=plant.tower.makeupCap;
    waterSupplyMassRate=plant.tower.core.mMakeup;
    z_WaterLossRate=z_WaterRate;z_WaterSupplyMassRate=waterSupplyMassRate;
    z_WaterSupplyRate=waterSupplyMassRate/plant.tower.core.rhoWater*1000;
    z_WaterSupplyCap=waterSupplyCap;z_WaterSupplyCap_L_s=waterSupplyCap/plant.tower.core.rhoWater*1000;
    z_WaterReserveVolume=waterReserveVolume;z_WaterReserveMass=plant.tower.core.M;
    z_WaterReserveDelta=waterReserveVolume-basinInitial;
    z_WaterReserveTarget=basinTarget;z_WaterMinimumVolume=basinTrip;
    z_WaterLedgerActive=1;z_WaterBelowMinimum=if not plant.tower.wetEnabled then 1 else 0;
    z_WaterResourceValid=if plant.tower.wetEnabled then 1 else 0;
    z_FirstWaterInvalidTime=firstWaterInvalidTime;
    der(z_WaterSupplyCumulative)=z_WaterSupplyRate;
    der(z_WaterLedgerSupply)=z_WaterSupplyRate;der(z_WaterLedgerLoss)=z_WaterLossRate;
    der(z_WaterInvalidSeconds)=if not plant.tower.wetEnabled then 1 else 0;
    der(z_WaterBelowMinimumSeconds)=z_WaterBelowMinimum;
    z_WaterInventoryBalance=waterReserveVolume-basinInitial-(z_WaterLedgerSupply-z_WaterLedgerLoss)/1000;
    when not plant.tower.wetEnabled then
      waterResourceInvalid=true;
      firstWaterInvalidTime=if pre(waterResourceInvalid) then pre(firstWaterInvalidTime) else time;
    end when;
    annotation(experiment(StopTime=97200,Interval=60,Tolerance=1e-6),Diagram(coordinateSystem(extent={{-310,-135},{240,160}}),graphics={
      Text(extent={{-300,155},{235,135}},textString="60MW campus:2 isolated native CDUs + air branches -> common FWS ->3 native chillers -> condenser loop / tower"),
      Text(extent={{-300,-115},{235,-133}},textString="Blue supply / orange return are fluid connections. Aggregate halls and bank; assumptions, not calibrated site hardware."),
      Text(extent={{-295,85},{-240,45}},textString="Hall A\nRDHx20MW"),Text(extent={{-295,25},{-240,-15}},textString="Hall B\n17MW liquid\n3MW residual air"),Text(extent={{-295,-65},{-240,-100}},textString="Hall C\nAir20MW")}),Documentation(info="<html><p>Native Buildings14 CDU_epsNTU with integrated HX/valve/pump/PI, Carnot_TEva chiller bank, FlowControlled_dp FWS pump, FlowControlled_m_flow condenser pump with explicit low-water protection, physical-basin moist-air tower, native air/RDHx/cold-plate components with the separate new epsilon-NTU moist-air tower and mass/enthalpy-coupled basin. No algebraic shared-capacity allocator or custom chiller COP. Generic curves and pressure targets are assumptions. Pure water in separate FWS and rack loops; no mixing through CDU. Cold-plate generic resistance data are assumed aggregate values, not measured GPU curves. Tower nominal rating, constant-property psychrometrics, dry-air-flow exponent0.8 and safety thresholds remain assumptions; evaporation and basin inventory are now coupled physical mass/enthalpy states. This does not reproduce proprietary Simscape property tables or cavitation hydraulics. No waterside economizer, dry rejection, chiller staging or GPU throughput feedback is included in this native version.</p></html>"));
  end Campus;
  model IdealCampus "Separately compiled ideal-actuator control; same sensor convention and optional reserve ledger"
    extends Campus(final enableActuatorDynamics=false);
  end IdealCampus;

  function saturationPressure "Buck saturation pressure over liquid water; validity 0-80 degC"
    input Real T(unit="K"); output Real p(unit="Pa");
  protected Real t;
  algorithm
    t:=T-273.15;
    p:=611.21*exp((18.678-t/234.5)*t/(257.14+t));
  end saturationPressure;

  function humidityRatio
    input Real T(unit="K"); input Real phi; input Real p(unit="Pa"); output Real w;
  protected Real pv;
  algorithm
    pv:=min(.95*p,max(0,phi)*saturationPressure(T));
    w:=.621945*pv/(p-pv);
  end humidityRatio;

  function airEnthalpy "J per kg dry air, liquid-water reference 0 degC"
    input Real T(unit="K"); input Real w; output Real h(unit="J/kg");
  algorithm
    h:=1006*(T-273.15)+w*(2501000+1860*(T-273.15));
  end airEnthalpy;

  function saturatedAirEnthalpy
    input Real T(unit="K"); input Real p(unit="Pa"); output Real h(unit="J/kg");
  algorithm
    h:=airEnthalpy(T,humidityRatio(T,1,p));
  end saturatedAirEnthalpy;

  function meanSaturatedAirHeatCapacity "Mean saturation-curve heat capacity across hot/cold water temperatures"
    input Real T1(unit="K");input Real T2(unit="K");input Real p(unit="Pa");
    output Real c(unit="J/(kg.K)");
  protected Real tm;
  algorithm
    tm:=(T1+T2)/2;
    c:=if abs(T1-T2)>.01 then (saturatedAirEnthalpy(T1,p)-saturatedAirEnthalpy(T2,p))/(T1-T2)
       else (saturatedAirEnthalpy(tm+.01,p)-saturatedAirEnthalpy(tm-.01,p))/.02;
  end meanSaturatedAirHeatCapacity;

  function towerNominalUA "Infer conductance from hot/cold nominal performance, including evaporation mass debit"
    input Real mWater=20;input Real mAir=10;input Real THot=308.15;input Real TCold=302.15;
    input Real TAir=303.15;input Real phi=.4;input Real p=101325;input Real cpWater=4184;
    output Real UA;
  protected
    Real cs;Real cw;Real cm;Real cr;Real wi;Real hi;Real dh;Real lo;Real up;Real n;
    Real e;Real ex;Real de;Real he;Real te;Real me;Real q;Real target;
  algorithm
    cs:=meanSaturatedAirHeatCapacity(THot,TCold,p);
    cw:=mWater*cpWater/cs;cm:=min(cw,mAir);cr:=cm/max(cw,mAir);
    wi:=humidityRatio(TAir,phi,p);hi:=airEnthalpy(TAir,wi);dh:=saturatedAirEnthalpy(THot,p)-hi;
    assert(mWater*cpWater*(THot-TCold)<cm*dh,"Nominal requested cooling exceeds moist-air enthalpy capacity");
    lo:=1e-8;up:=100;
    for i in 1:100 loop
      n:=(lo+up)/2;
      ex:=exp(-n*(1-cr));
      e:=if abs(1-cr)<1e-6 then n/(1+n) else (1-ex)/(1-cr*ex);
      de:=1-exp(-n);he:=hi+e*dh/de;
      te:=THot-(saturatedAirEnthalpy(THot,p)-he)/cs;
      me:=max(0,cm*(humidityRatio(te,1,p)-wi)*de);
      q:=e*cm*dh;
      target:=mWater*cpWater*(THot-TCold)+me*cpWater*(TCold-273.15);
      if q>target then up:=n;else lo:=n;end if;
    end for;
    UA:=n*cm*(1006+1860*wi);
  end towerNominalUA;

  model BasinTowerCore "Coupled moist-air heat/mass transfer and physical open-water basin"
    parameter Real cpWater(unit="J/(kg.K)")=4184;
    parameter Real rhoWater(unit="kg/m3")=997;
    parameter Real UA(unit="W/K")=towerNominalUA() "Inferred from declared nominal rating; not fitted field data";
    parameter Real mAirNominal(unit="kg/s")=10;
    parameter Real airFlowExponent=.8 "Assumed turbulent forced-convection scaling; transport properties held constant";
    parameter Real area(unit="m2")=15;
    parameter Real VInitial(unit="m3")=7.5;
    parameter Real VTarget(unit="m3")=7.5;
    parameter Real VTrip(unit="m3")=1.5;
    parameter Real VRestart(unit="m3")=3;
    parameter Real TInitial(unit="K")=302.15;
    parameter Real TMakeup(unit="K")=296.15;
    parameter Real refillGain(unit="1/s")=1/300;
    parameter Real driftFraction=0;
    parameter Real cyclesOfConcentration=0 "0 disables blowdown; >1 enables ideal concentration relation";
    input Real TIn(unit="K");
    input Real mLoop(unit="kg/s") "Actual recirculation flow, nonnegative";
    input Real dryBulb(unit="K");
    input Real humidity;
    input Real pressure(unit="Pa");
    input Real mDryAir(unit="kg/s");
    input Real makeupCap(unit="kg/s");
    input Real wetCommand;
    output Boolean wetEnabled(start=true,fixed=true);
    output Real M(unit="kg",start=rhoWater*VInitial,fixed=true);
    output Real U(unit="J",start=rhoWater*VInitial*cpWater*(TInitial-273.15),fixed=true);
    output Real TBasin(unit="K"); output Real level(unit="m");
    output Real mEvap(unit="kg/s"); output Real mDrift(unit="kg/s"); output Real mBlow(unit="kg/s");
    output Real mMakeup(unit="kg/s"); output Real mLoss(unit="kg/s");
    output Real QAir(unit="W") "Full moist-air enthalpy gain, includes vapor enthalpy";
    output Real QLoop(unit="W") "Heat removed from recirculation, including basin storage/makeup effects";
    output Real HMakeup(unit="W"); output Real HLossLiquid(unit="W");
    output Real HWaterIn(unit="W"); output Real HWaterOut(unit="W");
    output Real IExternalMass(unit="kg",start=0,fixed=true);
    output Real INetBasinEnergy(unit="J",start=0,fixed=true);
    output Real IEvap(unit="kg",start=0,fixed=true);
    output Real IMakeup(unit="kg",start=0,fixed=true);
    output Real IQAir(unit="J",start=0,fixed=true);
    output Real IQLoop(unit="J",start=0,fixed=true);
    output Real IHLiquidLoss(unit="J",start=0,fixed=true);
    output Real IHMakeup(unit="J",start=0,fixed=true);
    output Real massResidual(unit="kg"); output Real energyResidual(unit="J");
    output Real cpSat(unit="J/(kg.K)"); output Real NTU; output Real effectiveness;
    output Real UAEffective(unit="W/K");
    output Real TEffective(unit="K"); output Real wIn; output Real wSatEffective;
  protected
    Real hInAir; Real hSatIn; Real cWater; Real cAir; Real cMin; Real cMax; Real cr;
    Real cpAir; Real ex; Real wetFactor; Real qPotential; Real evapPotential;
    Real hEffective; Real oneMinusExp; Real hBasin;
  equation
    assert(VTrip>0 and VRestart>VTrip and VTarget>=VRestart,"Require 0 < trip < restart <= target basin volume");
    assert(M>rhoWater*VTrip*.98,"Physical basin inventory fell below protected low-water boundary");
    assert(humidity>=0 and humidity<=1 and pressure>50000,"Moist-air input out of domain");
    assert(TIn>273.15 and TIn<353.15 and dryBulb>273.15 and dryBulb<333.15,"Tower approximation is only supported for liquid-water nonfreezing conditions");
    when M<=rhoWater*VTrip then
      wetEnabled=false;
    elsewhen M>=rhoWater*VRestart then
      wetEnabled=true;
    end when;
    level=M/(rhoWater*area);
    TBasin=273.15+U/(max(M,1)*cpWater);
    hBasin=cpWater*(TBasin-273.15);
    wIn=humidityRatio(dryBulb,humidity,pressure);
    hInAir=airEnthalpy(dryBulb,wIn);
    hSatIn=saturatedAirEnthalpy(TIn,pressure);
    cpSat=meanSaturatedAirHeatCapacity(TIn,TBasin,pressure);
    cpAir=1006+1860*wIn;
    cWater=max(0,mLoop)*cpWater/max(cpSat,1);
    cAir=max(0,mDryAir);
    cMin=max(1e-8,min(cWater,cAir)); cMax=max(1e-8,max(cWater,cAir));cr=cMin/cMax;
    UAEffective=if mDryAir>1e-8 then UA*(mDryAir/mAirNominal)^airFlowExponent else 0;
    NTU=UAEffective/(cMin*cpAir);
    ex=exp(-min(700,NTU*max(0,1-cr)));
    effectiveness=if abs(1-cr)<1e-6 then NTU/(1+NTU) else (1-ex)/(1-cr*ex);
    oneMinusExp=1-exp(-min(700,NTU));
    hEffective=hInAir+effectiveness*(hSatIn-hInAir)/max(oneMinusExp,1e-10);
    TEffective=TIn-(hSatIn-hEffective)/max(cpSat,1);
    wSatEffective=humidityRatio(TEffective,1,pressure);
    wetFactor=if wetEnabled and wetCommand>.5 and mLoop>1e-6 and mDryAir>1e-6 then 1 else 0;
    qPotential=max(0,effectiveness*cMin*(hSatIn-hInAir));
    evapPotential=max(0,cMin*(wSatEffective-wIn)*oneMinusExp);
    QAir=wetFactor*qPotential;
    mEvap=wetFactor*evapPotential;
    mDrift=wetFactor*driftFraction*max(mLoop,0);
    mBlow=if cyclesOfConcentration>1 then max(0,mEvap/(cyclesOfConcentration-1)-mDrift) else 0;
    mLoss=mEvap+mDrift+mBlow;
    mMakeup=min(max(makeupCap,0),max(0,refillGain*(rhoWater*VTarget-M)));
    HMakeup=mMakeup*cpWater*(TMakeup-273.15);
    HLossLiquid=(mDrift+mBlow)*hBasin;
    HWaterIn=max(mLoop,0)*cpWater*(TIn-273.15);
    HWaterOut=max(mLoop,0)*hBasin;
    QLoop=HWaterIn-HWaterOut;
    der(M)=mMakeup-mLoss;
    der(U)=QLoop-QAir+HMakeup-HLossLiquid;
    der(IExternalMass)=mMakeup-mLoss;
    der(INetBasinEnergy)=QLoop-QAir+HMakeup-HLossLiquid;
    der(IEvap)=mEvap;der(IMakeup)=mMakeup;der(IQAir)=QAir;der(IQLoop)=QLoop;
    der(IHLiquidLoss)=HLossLiquid;der(IHMakeup)=HMakeup;
    massResidual=M-rhoWater*VInitial-IExternalMass;
    energyResidual=U-rhoWater*VInitial*cpWater*(TInitial-273.15)-INetBasinEnergy;
    annotation(Documentation(info="<html><p>Independent constant-property epsilon-NTU moist-air tower with a lumped open-water basin. Physics follows publicly documented counterflow enthalpy/humidity equations. Buck saturation pressure, constant dry-air/water-vapor heat capacities and assumed UA are approximations; this is not a bitwise implementation of proprietary Simscape TL-MA thermophysical tables or transport correlations. External makeup, evaporation, drift and blowdown alter basin mass and energy. Low-water hysteresis is an explicit safety interlock, not a calibrated cavitation, wetting or pump NPSH model.</p><p>Energy reference: liquid water enthalpy zero at 0 C. Air enthalpy includes added vapor full enthalpy; latent heat is not subtracted a second time.</p></html>"));
  end BasinTowerCore;

  model EvaporativeTower "Hydraulic adapter for the new open-water basin tower"
    replaceable package Medium=Water;
    parameter Real m_flow_nominal(unit="kg/s")=3820;
    parameter Real UA(unit="W/K")=towerNominalUA(mWater=m_flow_nominal,mAir=mAirNominal,phi=.6);
    parameter Real mAirNominal(unit="kg/s")=2800;
    parameter Real PFanNominal(unit="W")=2.4e6;
    parameter Real VInitial(unit="m3")=75;
    parameter Real VTarget(unit="m3")=75;
    parameter Real VTrip(unit="m3")=15;
    parameter Real VRestart(unit="m3")=30;
    parameter Real driftFraction=.00002;
    parameter Real cyclesOfConcentration=4;
    parameter Real TInitial(unit="K")=302.15;
    input Real dryBulb(unit="K");
    input Real humidity;
    input Real pressure(unit="Pa");
    input Real y;
    input Real makeupCap(unit="kg/s");
    Modelica.Fluid.Interfaces.FluidPort_a port_a(redeclare package Medium=Medium);
    Modelica.Fluid.Interfaces.FluidPort_b port_b(redeclare package Medium=Medium);
    BasinTowerCore core(cpWater=Medium.cp_const,UA=UA,mAirNominal=mAirNominal,VInitial=VInitial,VTarget=VTarget,
      VTrip=VTrip,VRestart=VRestart,TInitial=TInitial,driftFraction=driftFraction,cyclesOfConcentration=cyclesOfConcentration);
    output Real m_flow(unit="kg/s")=port_a.m_flow;
    output Real PFan(unit="W"); output Real TLvg(unit="K")=core.TBasin;
    output Real Q_flow(unit="W")=-core.QLoop;
    output Boolean wetEnabled=core.wetEnabled;
  equation
    port_a.m_flow+port_b.m_flow=0;
    port_a.p-port_b.p=30000*port_a.m_flow*abs(port_a.m_flow)/m_flow_nominal^2;
    port_a.h_outflow=Medium.cp_const*(core.TBasin-273.15);
    port_b.h_outflow=Medium.cp_const*(core.TBasin-273.15);
    port_a.Xi_outflow=zeros(Medium.nXi);port_b.Xi_outflow=zeros(Medium.nXi);
    port_a.C_outflow=zeros(Medium.nC);port_b.C_outflow=zeros(Medium.nC);
    core.TIn=273.15+inStream(port_a.h_outflow)/Medium.cp_const;
    core.mLoop=max(port_a.m_flow,0);core.dryBulb=dryBulb;core.humidity=humidity;core.pressure=pressure;
    core.mDryAir=if core.wetEnabled then mAirNominal*max(0,min(y,1)) else 0;
    core.makeupCap=makeupCap;core.wetCommand=if core.wetEnabled then 1 else 0;
    PFan=if core.wetEnabled then PFanNominal*max(0,min(y,1))^3 else 0;
    assert(port_a.m_flow>=-1e-5,"Tower hydraulic adapter requires forward recirculation");
  end EvaporativeTower;

  model ComponentBenchmark "Open, matched tower boundary; data table columns documented in builder"
    parameter String inputFile="";
    parameter Real UA(unit="W/K")=towerNominalUA();
    parameter Real VInitial(unit="m3")=7.5;
    parameter Real VTarget(unit="m3")=7.5;
    parameter Real VTrip(unit="m3")=1.5;
    parameter Real VRestart(unit="m3")=3;
    parameter Real TInitial(unit="K")=302.15;
    parameter Real TMakeup(unit="K")=296.15;
    Modelica.Blocks.Sources.CombiTimeTable dat(tableOnFile=true,fileName=inputFile,tableName="tower",columns={2,3,4,5,6,7,8},y(unit={"K","kg/s","K","1","Pa","kg/s","kg/s"}),smoothness=Modelica.Blocks.Types.Smoothness.ConstantSegments);
    BasinTowerCore tower(UA=UA,VInitial=VInitial,VTarget=VTarget,VTrip=VTrip,VRestart=VRestart,TInitial=TInitial,TMakeup=TMakeup);
    output Real z_TIn=tower.TIn;output Real z_TBasin=tower.TBasin;output Real z_M=tower.M;output Real z_U=tower.U;
    output Real z_mEvap=tower.mEvap;output Real z_mMakeup=tower.mMakeup;output Real z_mDrift=tower.mDrift;output Real z_mBlow=tower.mBlow;
    output Real z_QAir=tower.QAir;output Real z_QLoop=tower.QLoop;output Real z_wetEnabled=if tower.wetEnabled then 1 else 0;
    output Real z_mLoop=tower.mLoop;output Real z_mDryAir=tower.mDryAir;output Real z_Tdb=tower.dryBulb;output Real z_RH=tower.humidity;output Real z_p=tower.pressure;
    output Real z_level=tower.level;output Real z_HWaterIn=tower.HWaterIn;output Real z_HWaterOut=tower.HWaterOut;
    output Real z_HMakeup=tower.HMakeup;output Real z_HLossLiquid=tower.HLossLiquid;
    output Real z_IExternalMass=tower.IExternalMass;output Real z_INetBasinEnergy=tower.INetBasinEnergy;
    output Real z_IEvap=tower.IEvap;output Real z_IMakeup=tower.IMakeup;output Real z_IQAir=tower.IQAir;
    output Real z_IQLoop=tower.IQLoop;
    output Real z_IHLiquidLoss=tower.IHLiquidLoss;output Real z_IHMakeup=tower.IHMakeup;
    output Real z_massResidual=tower.massResidual;output Real z_energyResidual=tower.energyResidual;
    output Real z_NTU=tower.NTU;output Real z_effectiveness=tower.effectiveness;output Real z_cpSat=tower.cpSat;
    output Real z_TEffective=tower.TEffective;
    output Real z_UAEffective=tower.UAEffective;
  equation
    tower.TIn=dat.y[1];tower.mLoop=if tower.wetEnabled then dat.y[2] else 0;
    tower.dryBulb=dat.y[3];tower.humidity=dat.y[4];tower.pressure=dat.y[5];
    tower.mDryAir=if tower.wetEnabled then dat.y[6] else 0;tower.makeupCap=dat.y[7];tower.wetCommand=1;
    annotation(experiment(StopTime=14400,Interval=2.5,Tolerance=1e-8));
  end ComponentBenchmark;

  annotation(uses(Modelica(version="4.1.0"),Buildings(version="14.0.0")));
end MCSCUSWaterPhysics;
