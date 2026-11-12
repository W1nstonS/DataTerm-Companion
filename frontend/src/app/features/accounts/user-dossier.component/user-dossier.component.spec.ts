import { ComponentFixture, TestBed } from '@angular/core/testing';
import { UserDossierComponent } from './user-dossier.component';

describe('UserDossierComponent', () => {
  let component: UserDossierComponent;
  let fixture: ComponentFixture<UserDossierComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [UserDossierComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(UserDossierComponent);
    component = fixture.componentInstance;
    await fixture.whenStable();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
