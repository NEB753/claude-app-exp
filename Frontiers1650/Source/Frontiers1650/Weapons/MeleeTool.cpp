#include "Weapons/MeleeTool.h"
#include "Interaction/GrabbableComponent.h"
#include "Interaction/FrontiersHandComponent.h"
#include "Survival/SurvivalComponent.h"
#include "Core/FrontiersTypes.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/DamageType.h"
#include "Kismet/GameplayStatics.h"
#include "UObject/ConstructorHelpers.h"

AMeleeTool::AMeleeTool()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	Tags.Add(FrontiersTags::Axe);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cyl(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));

	// 60 cm haft along local +Z, iron head at the top. Root is an unscaled capsule so child offsets are in real cm.
	Body = CreateDefaultSubobject<UCapsuleComponent>(TEXT("Body"));
	SetRootComponent(Body);
	Body->InitCapsuleSize(2.f, 30.f);
	Body->SetCollisionProfileName(TEXT("PhysicsActor"));
	Body->SetSimulatePhysics(true);
	Body->BodyInstance.SetMassOverride(1.2f, true);

	Haft = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Haft"));
	Haft->SetupAttachment(Body);
	if (Cyl.Succeeded()) Haft->SetStaticMesh(Cyl.Object);
	Haft->SetRelativeScale3D(FVector(0.03f, 0.03f, 0.6f));
	Haft->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	HeadMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("HeadMesh"));
	HeadMesh->SetupAttachment(Body);
	if (Cube.Succeeded()) HeadMesh->SetStaticMesh(Cube.Object);
	HeadMesh->SetRelativeLocation(FVector(0.f, 5.f, 27.f));
	HeadMesh->SetRelativeScale3D(FVector(0.04f, 0.14f, 0.08f));
	HeadMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	HeadZone = CreateDefaultSubobject<UBoxComponent>(TEXT("HeadZone"));
	HeadZone->SetupAttachment(Body);
	HeadZone->SetRelativeLocation(FVector(0.f, 7.f, 27.f));
	HeadZone->SetBoxExtent(FVector(3.f, 8.f, 5.f));
	HeadZone->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
	HeadZone->SetGenerateOverlapEvents(true);

	Grip = CreateDefaultSubobject<UGrabbableComponent>(TEXT("Grip"));
	Grip->SetupAttachment(Body);
	Grip->SetRelativeLocation(FVector(0.f, 0.f, -20.f));
	Grip->GripMode = EFrontiersGripMode::Free;
	Grip->HandPose = EFrontiersHandPose::Fist;
	Grip->GrabRadius = 30.f;
	Grip->FollowSpeed = 30.f; // a little weight in the swing
}

void AMeleeTool::BeginPlay()
{
	Super::BeginPlay();
	HeadZone->OnComponentBeginOverlap.AddDynamic(this, &AMeleeTool::OnHeadOverlap);
}

void AMeleeTool::OnGrabbed_Implementation(UFrontiersHandComponent* Hand, UGrabbableComponent* InGrip)
{
	LastHeadPos = HeadZone->GetComponentLocation();
	HeadVelocity = FVector::ZeroVector;
	SetActorTickEnabled(true);
}

void AMeleeTool::OnReleased_Implementation(UFrontiersHandComponent* Hand, UGrabbableComponent* InGrip)
{
	SetActorTickEnabled(false);
}

void AMeleeTool::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const FVector P = HeadZone->GetComponentLocation();
	if (DeltaSeconds > KINDA_SMALL_NUMBER)
	{
		HeadVelocity = FMath::Lerp(HeadVelocity, (P - LastHeadPos) / DeltaSeconds, 0.5f);
	}
	LastHeadPos = P;
}

void AMeleeTool::OnHeadOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult)
{
	UFrontiersHandComponent* Hand = UGrabbableComponent::GetPrimaryHand(this);
	if (!Hand || !OtherActor || OtherActor == this || OtherActor == Hand->GetOwner()) return;

	const float Now = GetWorld()->GetTimeSeconds();
	const float Speed = HeadVelocity.Size();
	if (Speed < MinSpeed || Now - LastHitTime < HitCooldown) return;
	LastHitTime = Now;

	const float Damage = BaseDamage * FMath::Clamp(Speed / ReferenceSpeed, 0.4f, 1.5f);
	FHitResult Hit = SweepResult;
	if (!bFromSweep)
	{
		Hit.ImpactPoint = HeadZone->GetComponentLocation();
		Hit.Location = Hit.ImpactPoint;
		Hit.HitObjectHandle = FActorInstanceHandle(OtherActor);
		Hit.Component = OtherComp;
		Hit.Item = OtherBodyIndex; // instanced meshes: which instance (the island's trees are HISM instances)
	}
	APawn* Pawn = Cast<APawn>(Hand->GetOwner());
	UGameplayStatics::ApplyPointDamage(OtherActor, Damage, HeadVelocity.GetSafeNormal(), Hit, Pawn ? Pawn->GetController() : nullptr, this, UDamageType::StaticClass());
	Hand->PlayHaptic(FMath::Clamp(Speed / ReferenceSpeed, 0.3f, 1.f), 0.06f);
	if (Pawn)
	{
		if (USurvivalComponent* S = Pawn->FindComponentByClass<USurvivalComponent>()) S->SpendStamina(StaminaPerSwing);
	}
}
